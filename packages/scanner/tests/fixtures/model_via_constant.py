"""Fixture: model name is bound to a module-level constant, then referenced
by identifier in the call. Exercises the variable-flow trace in _extract_model.
"""
from openai import OpenAI

MODEL = "gpt-4o"
EMBED_MODEL: str = "text-embedding-3-large"

client = OpenAI()

resp = client.chat.completions.create(
    model=MODEL,
    messages=[{"role": "user", "content": "hi"}],
)

emb = client.embeddings.create(
    model=EMBED_MODEL,
    input="hello",
)
