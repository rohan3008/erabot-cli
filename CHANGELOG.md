# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.1.0] — 2026-04-15

### Added

- `erabot scan <path>` — local tree-sitter LLM SDK call detection. Table
  or JSON output. No network, no API key required.
- `erabot audit <path>` — uploads detection output to `api.erabot.ai`,
  polls until complete, downloads `agent-instructions.md`. Requires
  `ERABOT_API_KEY` env var.
- `erabot apply [path]` — wraps `claude-code apply agent-instructions.md`.
  Errors with helpful install link if `claude-code` is not on `PATH`.
- `erabot version` — print version.
- `erabot-scanner` package — tree-sitter detector exposed standalone for
  integrations that don't want the CLI.
- Detection patterns for OpenAI, Anthropic, Google Gemini, LangChain,
  LlamaIndex, LiteLLM across Python, TypeScript, JavaScript.
- 16 tests (6 scanner + 10 CLI) running on Python 3.10, 3.11, 3.12, 3.13.
- MIT license.
- CI workflow runs pytest on every push and PR.
- Release workflow publishes both packages to PyPI on tag push via
  trusted publishing.
