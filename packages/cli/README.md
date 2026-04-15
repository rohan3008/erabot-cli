# erabot

Open-source LLM cost scanner. Find token waste in any codebase.

```bash
pip install erabot

# Local scan, no network
erabot scan ./src

# Full audit (requires free ERABOT_API_KEY from https://erabot.ai)
erabot audit ./src

# Apply the audit's agent-instructions.md via Claude Code
erabot apply
```

See [the monorepo README](https://github.com/rohan3008/erabot-cli) for
the full story, what's open, what's closed, and how to contribute.

MIT.
