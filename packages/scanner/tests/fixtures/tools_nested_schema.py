"""Fixture: single tool definition with a nested JSON schema.

The old brace-counting heuristic reports ~7 tools here because it counts
every nested object literal. Exercises _count_tools (depth-aware).
"""
from openai import OpenAI

client = OpenAI()

client.chat.completions.create(
    model="gpt-4o",
    messages=[{"role": "user", "content": "weather?"}],
    tools=[
        {
            "type": "function",
            "function": {
                "name": "get_weather",
                "description": "Get current weather",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "location": {"type": "string", "description": "City"},
                        "units": {"type": "string", "enum": ["c", "f"]},
                    },
                    "required": ["location"],
                },
            },
        },
    ],
)
