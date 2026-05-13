"""Fixture: OpenAI vision calls with explicit detail levels.

Exercises _estimate_vision: detail="high" → 765 tokens, detail="low" → 85,
detail unspecified or "auto" → 170.
"""
from openai import OpenAI

client = OpenAI()

# Single image, detail=high (765 tokens)
client.chat.completions.create(
    model="gpt-4o",
    messages=[{
        "role": "user",
        "content": [
            {"type": "image_url", "image_url": {"url": "x", "detail": "high"}},
        ],
    }],
)

# Single image, detail=low (85 tokens)
client.chat.completions.create(
    model="gpt-4o",
    messages=[{
        "role": "user",
        "content": [
            {"type": "image_url", "image_url": {"url": "x", "detail": "low"}},
        ],
    }],
)
