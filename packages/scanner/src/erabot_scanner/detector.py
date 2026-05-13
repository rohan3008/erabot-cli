"""Tree-sitter multi-language scanner for LLM SDK call detection.

Replaces the old filesystem-based CodeScanner with AST-based detection that
operates on the normalized file list contract: List[{"path": str, "content": str}].

Detects LLM SDK calls (OpenAI, Anthropic, Google, LangChain, LlamaIndex, LiteLLM)
across Python, TypeScript, and JavaScript using structural tree-sitter queries.
"""

import json
import logging
import os
import re
from importlib.resources import files
from typing import Optional

from tree_sitter import Language, Parser, Query, QueryCursor, QueryError
from tree_sitter_language_pack import get_language

from .patterns import (
    get_language_name_for_extension,
    get_patterns_for_extension,
    get_supported_extensions,
)

logger = logging.getLogger(__name__)

# --- Language & Query Registry ---
# Cache both Language objects (expensive: dlopens a shared lib) and compiled
# Query objects (expensive: parses S-expressions). Both keyed by language name
# so a 10k-file scan loads each grammar / compiles each query exactly once.
_LANGUAGE_CACHE: dict[str, Language] = {}
_QUERY_CACHE: dict[str, Query] = {}
_TRACE_QUERY_CACHE: dict[str, Query] = {}


def _get_language(ext: str) -> Optional[Language]:
    """Get cached tree-sitter Language object for a file extension."""
    lang_name = get_language_name_for_extension(ext)
    if lang_name is None:
        return None

    if lang_name not in _LANGUAGE_CACHE:
        try:
            _LANGUAGE_CACHE[lang_name] = get_language(lang_name)
        except Exception as e:
            logger.error("Failed to load tree-sitter language '%s': %s", lang_name, e)
            return None

    return _LANGUAGE_CACHE[lang_name]


def _get_query(ext: str) -> Optional[Query]:
    """Get cached compiled tree-sitter Query for a file extension."""
    lang_name = get_language_name_for_extension(ext)
    if lang_name is None:
        return None
    cached = _QUERY_CACHE.get(lang_name)
    if cached is not None:
        return cached

    language = _get_language(ext)
    patterns = get_patterns_for_extension(ext)
    if language is None or not patterns:
        return None
    try:
        query = Query(language, patterns)
    except QueryError as e:
        logger.error("tree-sitter query compilation failed for '%s': %s", lang_name, e)
        return None
    _QUERY_CACHE[lang_name] = query
    return query


# --- Data tables (provider keywords, model aliases) ---
# Externalized to JSON under data/ so future versions can refresh them
# without a code release. Loaded once at import.
def _load_data(filename: str) -> dict:
    try:
        return json.loads(files("erabot_scanner.data").joinpath(filename).read_text())
    except (FileNotFoundError, json.JSONDecodeError) as e:
        logger.error("Failed to load data file '%s': %s", filename, e)
        return {}


_PROVIDER_DATA = _load_data("providers.json")
_MODEL_DATA = _load_data("models.json")

# Exact-match dict for sdk_module / chain_part captures (fast path).
_PROVIDER_KEYWORDS: dict[str, str] = _PROVIDER_DATA.get("keywords", {})

# Precomputed substring-fallback list, sorted longest-key-first so more specific
# keywords (e.g. "litellm.completion") match before shorter, ambiguous ones
# (e.g. "completion"). Computed once at import — was a per-call sort before.
_PROVIDER_KEYWORDS_SORTED: list[tuple[str, str]] = sorted(
    _PROVIDER_KEYWORDS.items(), key=lambda kv: len(kv[0]), reverse=True
)

# Model alias canonicalization (shorthand -> canonical name).
_MODEL_ALIASES: dict[str, str] = _MODEL_DATA.get("aliases", {})


def _infer_provider(call_text: str, captures: dict[str, list]) -> str:
    """Infer the LLM provider from the captured node text and sibling captures."""
    text_lower = call_text.lower()

    # Check sdk_module captures first (most reliable).
    for node in captures.get("sdk_module", []):
        module_name = node.text.decode("utf-8") if isinstance(node.text, bytes) else str(node.text)
        provider = _PROVIDER_KEYWORDS.get(module_name.lower())
        if provider:
            return provider

    # Check chain_part captures.
    for node in captures.get("chain_part", []):
        chain_name = node.text.decode("utf-8") if isinstance(node.text, bytes) else str(node.text)
        provider = _PROVIDER_KEYWORDS.get(chain_name.lower())
        if provider:
            return provider

    # Fall back to substring scanning. Precomputed sorted list avoids a
    # per-call sort; longest-keyword-first ensures e.g. "litellm" beats
    # "messages" on a litellm.completion(...) call.
    for keyword, provider in _PROVIDER_KEYWORDS_SORTED:
        if keyword in text_lower:
            return provider

    return "unknown"


def _extract_method_name_for_node(call_node, captures: dict[str, list]) -> str:
    """Extract the method name from the specific call node, not globally.

    Searches method_name captures that are descendants of the given call_node,
    falling back to the last attribute child of the call's function expression.
    """
    for node in captures.get("method_name", []):
        if call_node.start_byte <= node.start_byte <= call_node.end_byte:
            name = node.text.decode("utf-8") if isinstance(node.text, bytes) else str(node.text)
            return name

    func = None
    for child in call_node.children:
        if child.type in ("attribute", "member_expression"):
            func = child
            break
    if func is not None:
        for child in reversed(func.children):
            if child.type == "identifier" or child.type == "property_identifier":
                name = child.text.decode("utf-8") if isinstance(child.text, bytes) else str(child.text)
                return name

    return "unknown"


# --- Variable-flow trace ---
# File-level last-write-wins assignment map. Built once per file from a
# tree-sitter query so calls like `MODEL = "gpt-4o"; client.create(model=MODEL)`
# resolve the model locally instead of forcing the closed audit engine to
# do the trace with an LLM.
_TRACE_QUERIES: dict[str, str] = {
    "python": """
        (assignment
          left: (identifier) @var_name
          right: (string) @var_val)
    """,
    "typescript": """
        (variable_declarator
          name: (identifier) @var_name
          value: (string) @var_val)
    """,
    "javascript": """
        (variable_declarator
          name: (identifier) @var_name
          value: (string) @var_val)
    """,
}


def _get_trace_query(lang_name: str, language: Language) -> Optional[Query]:
    cached = _TRACE_QUERY_CACHE.get(lang_name)
    if cached is not None:
        return cached
    src = _TRACE_QUERIES.get(lang_name)
    if not src:
        return None
    try:
        q = Query(language, src)
    except QueryError as e:
        logger.error("Trace query compile failed for '%s': %s", lang_name, e)
        return None
    _TRACE_QUERY_CACHE[lang_name] = q
    return q


_QUOTE_STRIP = re.compile(r'^[bru]*(?:"""|\'\'\'|"|\')(.*?)(?:"""|\'\'\'|"|\')$', re.DOTALL)


def _strip_quotes(s: str) -> str:
    """Strip surrounding string quotes (handles f/b/r/u prefixes and triple quotes)."""
    m = _QUOTE_STRIP.match(s.strip())
    return m.group(1) if m else s.strip()


def _build_assignment_map(
    tree, content_bytes: bytes, lang_name: str, language: Language
) -> dict[str, str]:
    """Return identifier -> string-literal map for module-scope assignments."""
    q = _get_trace_query(lang_name, language)
    if q is None:
        return {}
    out: dict[str, str] = {}
    matches = QueryCursor(q).matches(tree.root_node)
    for _pattern_idx, caps in matches:
        name_nodes = caps.get("var_name", [])
        val_nodes = caps.get("var_val", [])
        if not name_nodes or not val_nodes:
            continue
        n = name_nodes[0]
        v = val_nodes[0]
        ident = content_bytes[n.start_byte:n.end_byte].decode("utf-8", errors="replace")
        raw = content_bytes[v.start_byte:v.end_byte].decode("utf-8", errors="replace")
        out[ident] = _strip_quotes(raw)
    return out


# --- Metadata Extractors ---
_RE_STREAMING = re.compile(r"stream\s*=\s*True|\.stream\s*\(", re.IGNORECASE)
_RE_VISION = re.compile(
    r"""["']type["']\s*[:=]\s*["']image_url["']|["']type["']\s*[:=]\s*["']image["']""",
    re.IGNORECASE,
)
_RE_VISION_DETAIL = re.compile(
    r"""["']detail["']\s*[:=]\s*["'](high|low|auto)["']""",
    re.IGNORECASE,
)
_RE_TOOL_ARRAY_OPEN = re.compile(r"\b(?:tools|functions)\s*[:=]\s*\[", re.IGNORECASE)
_RE_BATCH = re.compile(r"batches\.create", re.IGNORECASE)

# Per OpenAI vision pricing: low=85, high=765 (base; tile-dependent),
# auto/unspecified=170. Tile math is left to the closed pricing engine.
_IMAGE_TOKEN_COST = {"low": 85, "high": 765, "auto": 170}


# --- Model Extraction ---
# Match a model assigned as a string literal: model="gpt-4o", model: "claude-3"
_MODEL_RE = re.compile(
    r"""(?:model|engine|model_name)\s*[:=]\s*["']([a-zA-Z0-9._\-:/ ]+)["']""",
    re.IGNORECASE,
)
# Match a model assigned via identifier reference: model=MODEL, model: MODEL_NAME.
# Negative lookahead avoids matching the start of a quoted literal.
_MODEL_IDENT_RE = re.compile(
    r"""(?:model|engine|model_name)\s*[:=]\s*([A-Za-z_][A-Za-z0-9_]*)\b""",
    re.IGNORECASE,
)


def _canonicalize_model(raw: str) -> str:
    raw = raw.strip().lower()
    return _MODEL_ALIASES.get(raw, raw)


def _extract_model(
    call_text: str, assignment_map: Optional[dict[str, str]] = None
) -> Optional[str]:
    """Extract a model name from detected LLM call text.

    First tries a literal match (``model="gpt-4o"``). On miss, if an
    ``assignment_map`` is provided, falls back to looking up an identifier
    reference (``model=MODEL``) against the file-level constant map.
    """
    matches = _MODEL_RE.findall(call_text)
    if matches:
        return _canonicalize_model(matches[0])

    if assignment_map:
        for ident in _MODEL_IDENT_RE.findall(call_text):
            val = assignment_map.get(ident)
            if val:
                return _canonicalize_model(val)
    return None


def _estimate_vision(call_text: str) -> Optional[tuple[int, int]]:
    """Return (image_count, total_token_estimate) or None if no vision in call."""
    image_matches = _RE_VISION.findall(call_text)
    if not image_matches:
        return None
    count = len(image_matches)
    details = [d.lower() for d in _RE_VISION_DETAIL.findall(call_text)]
    if not details:
        return count, _IMAGE_TOKEN_COST["auto"] * count
    # If we found detail markers but fewer than images, attribute the markers
    # to the images that had them and default the rest to "auto".
    total = sum(_IMAGE_TOKEN_COST.get(d, _IMAGE_TOKEN_COST["auto"]) for d in details[:count])
    if len(details) < count:
        total += _IMAGE_TOKEN_COST["auto"] * (count - len(details))
    return count, total


def _count_tools(call_text: str) -> int:
    """Count top-level tool/function defs inside a tools=[...] or functions=[...] array.

    Walks the text from the opening ``[`` tracking string state and bracket
    depth so nested object literals inside one tool schema don't inflate
    the count. Returns 0 if no tools array is present.
    """
    m = _RE_TOOL_ARRAY_OPEN.search(call_text)
    if not m:
        return 0
    i = m.end()  # index just past the '['
    count = 0
    bracket_depth = 1  # we are inside the outer [
    brace_depth = 0
    in_string = False
    string_char = ""
    n = len(call_text)
    while i < n and bracket_depth > 0:
        c = call_text[i]
        if in_string:
            if c == "\\" and i + 1 < n:
                i += 2
                continue
            if c == string_char:
                in_string = False
            i += 1
            continue
        if c == '"' or c == "'":
            in_string = True
            string_char = c
        elif c == "[":
            bracket_depth += 1
        elif c == "]":
            bracket_depth -= 1
        elif c == "{":
            if bracket_depth == 1 and brace_depth == 0:
                count += 1
            brace_depth += 1
        elif c == "}":
            brace_depth -= 1
        i += 1
    return count


def _extract_call_metadata(
    call_text: str, assignment_map: Optional[dict[str, str]] = None
) -> dict:
    """Extract metadata flags from a detected LLM call's text."""
    meta: dict = {}

    model = _extract_model(call_text, assignment_map)
    if model is not None:
        meta["model"] = model

    if _RE_STREAMING.search(call_text):
        meta["streaming"] = True

    vision = _estimate_vision(call_text)
    if vision is not None:
        count, tokens = vision
        meta["has_vision"] = True
        meta["image_tokens_estimated"] = tokens
        meta["image_count"] = count

    tool_count = _count_tools(call_text)
    if tool_count > 0:
        meta["tools_detected"] = tool_count

    if _RE_BATCH.search(call_text):
        meta["batch_mode"] = True

    return meta


# --- Core Detection ---
def detect_llm_calls(file_path: str, content: str) -> list[dict]:
    """Detect LLM SDK calls in a single file using tree-sitter AST queries.

    Args:
        file_path: Path of the file (used for extension detection and finding metadata).
        content: Source code content of the file.

    Returns:
        List of finding dicts with keys:
            file_path, line, end_line, text, provider, method_name
    """
    ext = os.path.splitext(file_path)[1].lower()
    language = _get_language(ext)
    if language is None:
        return []
    lang_name = get_language_name_for_extension(ext)
    query = _get_query(ext)
    if query is None:
        return []

    parser = Parser(language)
    content_bytes = content.encode("utf-8")
    tree = parser.parse(content_bytes)

    captures = QueryCursor(query).captures(tree.root_node)

    llm_call_nodes = captures.get("llm_call", [])
    if not llm_call_nodes:
        return []

    # Build the file-level assignment map once, even if there are many calls.
    assignment_map: dict[str, str] = {}
    if lang_name is not None:
        assignment_map = _build_assignment_map(tree, content_bytes, lang_name, language)

    # Deduplicate: a single call may be captured by multiple pattern groups.
    seen_ranges: set[tuple[int, int]] = set()
    findings: list[dict] = []

    for node in llm_call_nodes:
        node_range = (node.start_byte, node.end_byte)
        if node_range in seen_ranges:
            continue
        seen_ranges.add(node_range)

        # Slice on bytes, not chars: tree-sitter returns byte offsets, but
        # str indexing is char-based and misaligns when the source has any
        # non-ASCII (em-dashes, accents, emoji, CJK, ...).
        call_text = content_bytes[node.start_byte:node.end_byte].decode("utf-8", errors="replace")
        provider = _infer_provider(call_text, captures)
        method_name = _extract_method_name_for_node(node, captures)

        model = _extract_model(call_text, assignment_map)

        finding = {
            "file_path": file_path,
            "line": node.start_point[0] + 1,  # 1-indexed
            "end_line": node.end_point[0] + 1,
            "text": call_text,
            "provider": provider,
            "method_name": method_name,
            "model": model,
            # Closed audit-API contract still expects this for cases the local
            # trace can't resolve. Slated for removal once api.erabot.ai ships
            # the matching update.
            "file_content": content,
        }

        metadata = _extract_call_metadata(call_text, assignment_map)
        finding.update(metadata)

        findings.append(finding)

    return findings


# --- File List Operations ---
def _scan_one(file_dict: dict) -> tuple[int, dict, list[dict]]:
    """Internal: scan one file, returning (count, file_dict, findings).

    Centralizes the per-file try/except so scan_files_for_llm_calls,
    prioritize_files, and prioritize_and_scan all share the same scan
    code path — eliminating the double-scan that prioritize_files used
    to perform.
    """
    path = file_dict.get("path", "")
    content = file_dict.get("content", "")
    if not path or not content:
        return 0, file_dict, []
    try:
        findings = detect_llm_calls(path, content)
    except Exception as e:
        logger.warning("Error scanning %s: %s", path, e)
        return 0, file_dict, []
    return len(findings), file_dict, findings


def scan_files_for_llm_calls(files: list[dict]) -> list[dict]:
    """Scan a list of normalized files for LLM SDK calls.

    Args:
        files: List of {"path": str, "content": str} dicts (normalizer contract).

    Returns:
        Flattened list of all finding dicts across all files.
    """
    all_findings: list[dict] = []
    for file_dict in files:
        _, _, findings = _scan_one(file_dict)
        all_findings.extend(findings)
    return all_findings


def prioritize_files(files: list[dict], max_files: int = 50) -> list[dict]:
    """Prioritize files by LLM call density and return top N.

    Per D-07: max 50 files per scan. Files are sorted by LLM call count
    (descending) so that the most LLM-heavy files are scanned first.
    Files with 0 LLM calls are included at the end (Gemini may still
    find optimization patterns in helper/utility code).
    """
    scored = [_scan_one(f) for f in files]
    scored.sort(key=lambda x: x[0], reverse=True)
    return [f for _, f, _ in scored[:max_files]]


def prioritize_and_scan(files: list[dict], max_files: int = 50) -> list[dict]:
    """Single-pass: prioritize files by LLM call density and return their findings.

    Equivalent to ``scan_files_for_llm_calls(prioritize_files(...))`` but
    scans each file exactly once. Prefer this for the audit upload path.
    """
    scored = [_scan_one(f) for f in files]
    scored.sort(key=lambda x: x[0], reverse=True)
    all_findings: list[dict] = []
    for _, _, findings in scored[:max_files]:
        all_findings.extend(findings)
    return all_findings
