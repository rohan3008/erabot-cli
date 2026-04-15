# Contributing to erabot-cli

Thanks for considering a contribution.

## Quickstart

```bash
git clone https://github.com/rohan3008/erabot-cli
cd erabot-cli
python -m venv .venv && source .venv/bin/activate
pip install -e packages/scanner -e packages/cli pytest

pytest packages/   # → 16 passed
erabot scan ./packages/cli  # → table of detected calls
```

## Project layout

- `packages/scanner/` — `erabot-scanner` Python package. Tree-sitter detector.
  Pure static analysis, no network.
- `packages/cli/` — `erabot` CLI. Depends on the scanner; talks to
  `api.erabot.ai` for the full audit pass.

Both ship from this monorepo on the same release tag.

## Adding a new language

The scanner detects LLM SDK calls per language via tree-sitter pattern files
in `packages/scanner/src/erabot_scanner/patterns/`. To add (say) Ruby:

1. Add the language name to the `LANGUAGE_REGISTRY` mapping in
   `patterns/__init__.py`.
2. Create `patterns/ruby.py` exporting `RUBY_PATTERNS` — a dict of tree-sitter
   query strings keyed by provider. Use `python.py` as the reference
   implementation.
3. Add a fixture under `packages/scanner/tests/fixtures/` calling at least one
   LLM SDK in Ruby.
4. Add a test in `packages/scanner/tests/test_detector.py` that asserts the
   fixture produces at least one detection with the right provider/model.

`pytest packages/scanner/tests/` should pass.

## Adding a new SDK provider for an existing language

Open `patterns/<lang>.py`, add a tree-sitter query for the new SDK's call
shape, and append a fixture + assertion under `tests/`.

## Pull request checklist

- [ ] `pytest packages/` passes
- [ ] New behavior has at least one test
- [ ] CHANGELOG.md updated under `## [Unreleased]`
- [ ] Conventional commit messages (`feat:`, `fix:`, `docs:`, etc.)

## Code style

- `ruff` for linting + formatting (config in repo root once added; for now
  match existing style).
- Type hints everywhere — Python 3.10+ syntax (`str | None`, not `Optional[str]`).
- No comments explaining what the code does — comments are for the *why*.

## DCO sign-off

Sign your commits with `git commit -s` to certify the
[Developer Certificate of Origin](https://developercertificate.org/). No CLA.

## Reporting bugs

Open an issue with the bug-report template. Include:
- erabot version (`erabot version`)
- Python version
- Minimal code snippet that triggers the issue
- What you expected vs. what happened

## Reporting security issues

Email `security@erabot.ai` instead of opening a public issue. We respond
within 24 hours and credit ethical researchers in the CHANGELOG.
