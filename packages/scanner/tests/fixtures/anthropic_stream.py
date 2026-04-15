"""Small Anthropic fixture for scanner tests (messages.create)."""
from anthropic import Anthropic

client = Anthropic()


def reply(prompt: str) -> str:
    resp = client.messages.create(
        model="claude-3-opus-20240229",
        max_tokens=1000,
        messages=[{"role": "user", "content": prompt}],
    )
    return resp.content[0].text
