"""erabot-scanner — Tree-sitter based LLM SDK call detector.

Pure static analysis. No network. No LLM calls. No savings projection.
Detects LLM API call sites (OpenAI, Anthropic, Google, LangChain,
LlamaIndex, LiteLLM) across Python, TypeScript, and JavaScript.

Public API:
    scan_files(files) -> list[dict]
        Accepts: [{"path": str, "content": str}, ...]
        Returns: list of detection dicts with file_path, line_number,
                 model, provider, streaming, has_tools, etc.

    detect_llm_calls(file_path, content) -> list[dict]
        Single-file convenience wrapper.
"""

from .detector import (
    detect_llm_calls,
    scan_files_for_llm_calls as scan_files,
)

__version__ = "0.1.0"
__all__ = ["detect_llm_calls", "scan_files"]
