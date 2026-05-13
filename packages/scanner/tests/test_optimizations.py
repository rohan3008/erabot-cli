"""Tests for the scanner cost-optimization changes.

Covers:
  - S1-1: Query/Language objects are cached across scans
  - S1-2: prioritize_and_scan scans each file exactly once
  - S1-3: provider matcher resolves litellm.completion correctly
  - S2-1: variable-flow trace resolves `model=CONSTANT` references
  - S2-2: vision-token estimate honours detail levels;
          tool-count is depth-aware (no false inflation from nested schemas)
"""
from pathlib import Path

import pytest

from erabot_scanner import detect_llm_calls, scan_files
from erabot_scanner import detector as _detector


FIXTURES = Path(__file__).parent / "fixtures"


def _load(name: str) -> list[dict]:
    text = (FIXTURES / name).read_text()
    return [{"path": name, "content": text}]


# --- S1-1: Query cache ---

def test_query_cache_reuses_compiled_query():
    """Scanning many files should compile each language's Query exactly once."""
    _detector._QUERY_CACHE.clear()
    files = _load("simple_openai.py") * 5 + _load("anthropic_stream.py") * 5
    # Re-uniqueify paths so prioritize_files doesn't dedup-by-content-equality
    for i, f in enumerate(files):
        f["path"] = f"{i}_{f['path']}"
    scan_files(files)
    # Python is the only language touched; expect exactly one cached Query.
    assert "python" in _detector._QUERY_CACHE
    assert len(_detector._QUERY_CACHE) == 1


# --- S1-2: single-pass prioritize_and_scan ---

def test_prioritize_and_scan_scans_each_file_once(monkeypatch):
    counts: dict[str, int] = {}
    original = _detector.detect_llm_calls

    def counting(path, content):
        counts[path] = counts.get(path, 0) + 1
        return original(path, content)

    monkeypatch.setattr(_detector, "detect_llm_calls", counting)

    files = _load("simple_openai.py") + _load("anthropic_stream.py")
    findings = _detector.prioritize_and_scan(files, max_files=50)
    assert findings, "expected findings"
    for path, n in counts.items():
        assert n == 1, f"{path} scanned {n} times (expected 1)"


# --- S1-3: provider precedence (litellm beats openai's 'completion') ---

def test_litellm_completion_resolves_to_litellm():
    findings = scan_files(_load("litellm_completion.py"))
    assert findings, "scanner should detect litellm.completion"
    providers = {f.get("provider") for f in findings}
    assert "litellm" in providers, f"expected litellm, got {providers}"


# --- S2-1: variable-flow trace ---

def test_model_resolves_via_module_constant():
    findings = scan_files(_load("model_via_constant.py"))
    models = {f.get("model") for f in findings if f.get("model")}
    assert "gpt-4o" in models, f"expected gpt-4o resolved via MODEL constant, got {models}"
    assert "text-embedding-3-large" in models, (
        f"expected text-embedding-3-large resolved via EMBED_MODEL, got {models}"
    )


def test_model_literal_still_works_alongside_trace():
    # Sanity: legacy literal extraction must still work when no trace is needed.
    findings = scan_files(_load("simple_openai.py"))
    models = {f.get("model") for f in findings if f.get("model")}
    assert any(m and m.startswith("gpt") for m in models)


# --- S2-2: vision detail-level token estimate ---

def test_vision_detail_levels_use_correct_token_costs():
    findings = scan_files(_load("vision_detail_levels.py"))
    estimates = [f.get("image_tokens_estimated") for f in findings if f.get("has_vision")]
    # Two vision calls in the fixture: one high (765), one low (85)
    assert 765 in estimates, f"expected 765 for detail=high, got {estimates}"
    assert 85 in estimates, f"expected 85 for detail=low, got {estimates}"


# --- S2-2: tool-count depth awareness ---

def test_tool_count_is_depth_aware():
    findings = scan_files(_load("tools_nested_schema.py"))
    # The fixture has exactly one tool definition with a nested JSON schema.
    tool_counts = [f.get("tools_detected") for f in findings if f.get("tools_detected")]
    assert tool_counts, "expected at least one finding with tools_detected"
    assert all(c == 1 for c in tool_counts), (
        f"expected tools_detected == 1 (depth-aware); got {tool_counts}"
    )


# --- S3-1: provider/model data tables loaded from JSON ---

def test_provider_data_loaded_from_json():
    assert _detector._PROVIDER_KEYWORDS, "providers.json should populate _PROVIDER_KEYWORDS"
    assert _detector._PROVIDER_KEYWORDS.get("litellm") == "litellm"
    assert _detector._PROVIDER_KEYWORDS_SORTED[0][0] == max(
        _detector._PROVIDER_KEYWORDS, key=len
    ), "sorted list should be longest-first"


def test_model_aliases_loaded_from_json():
    assert _detector._MODEL_ALIASES, "models.json should populate _MODEL_ALIASES"
    assert _detector._MODEL_ALIASES.get("gpt4") == "gpt-4"
