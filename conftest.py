"""Repo-root conftest.

Sandboxed CI/eval environments cannot reach the tree_sitter_language_pack
parser CDN. Pre-populate the scanner's language cache from the standalone
tree_sitter_python/typescript/javascript wheels, which ship the parsers
in-process. Production code is unchanged.
"""
from __future__ import annotations

import importlib


def _preload_languages() -> None:
    try:
        from tree_sitter import Language
        import tree_sitter_python
        import tree_sitter_typescript
        import tree_sitter_javascript
    except ImportError:
        return

    detector = importlib.import_module("erabot_scanner.detector")
    detector._LANGUAGE_CACHE.setdefault("python", Language(tree_sitter_python.language()))
    detector._LANGUAGE_CACHE.setdefault("typescript", Language(tree_sitter_typescript.language_typescript()))
    detector._LANGUAGE_CACHE.setdefault("javascript", Language(tree_sitter_javascript.language()))


_preload_languages()
