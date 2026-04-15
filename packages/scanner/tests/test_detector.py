"""Golden-output tests for the tree-sitter scanner.

These don't try to lock the exact detection dict shape (the backend
port may still shift field names). They lock the essential contract:
when code calls an LLM SDK, the scanner finds it with the right model
and provider; when code has no LLM calls, the scanner is silent.
"""
from pathlib import Path

import pytest

from erabot_scanner import scan_files, detect_llm_calls


FIXTURES = Path(__file__).parent / "fixtures"


def _load(name: str) -> list[dict]:
    text = (FIXTURES / name).read_text()
    return [{"path": name, "content": text}]


def test_detects_openai_chat_completion():
    findings = scan_files(_load("simple_openai.py"))
    assert len(findings) >= 1, "scanner should detect the chat.completions.create call"
    models = {f.get("model") for f in findings if f.get("model")}
    assert any(m and m.startswith("gpt") for m in models), f"expected a gpt-* model in {models}"
    providers = {f.get("provider") for f in findings}
    assert "openai" in providers


def test_detects_openai_embeddings_call():
    findings = scan_files(_load("simple_openai.py"))
    # simple_openai.py has both chat.completions AND embeddings; expect 2+ findings
    assert len(findings) >= 2
    models = {f.get("model") for f in findings if f.get("model")}
    assert "text-embedding-3-small" in models


def test_detects_anthropic_streaming():
    findings = scan_files(_load("anthropic_stream.py"))
    assert len(findings) >= 1
    models = {f.get("model") for f in findings if f.get("model")}
    assert any(m and m.startswith("claude") for m in models), f"expected a claude-* model in {models}"
    providers = {f.get("provider") for f in findings}
    assert "anthropic" in providers


def test_returns_empty_for_no_llm_code():
    findings = scan_files([
        {"path": "math_utils.py", "content": "def add(a, b):\n    return a + b\n"}
    ])
    assert findings == []


def test_detect_llm_calls_single_file_convenience():
    # The alternate single-file entry point should behave the same.
    content = (FIXTURES / "simple_openai.py").read_text()
    findings = detect_llm_calls("simple_openai.py", content)
    assert len(findings) >= 1


def test_scans_multiple_files():
    files = _load("simple_openai.py") + _load("anthropic_stream.py")
    findings = scan_files(files)
    # OpenAI file has 2+ (chat + embed), Anthropic has 1 → 3+ total
    assert len(findings) >= 3
    # Each finding reports which file it came from
    paths = {f.get("file_path") for f in findings}
    assert "simple_openai.py" in paths
    assert "anthropic_stream.py" in paths
