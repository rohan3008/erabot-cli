"""Fixture: litellm.completion(...) — provider precedence regression.

Without longest-keyword-first matching, this resolves to "openai" because
"completion" is in the keyword table. The sorted-list invariant ensures
"litellm" wins.
"""
import litellm

resp = litellm.completion(
    model="gpt-4o-mini",
    messages=[{"role": "user", "content": "hi"}],
)
