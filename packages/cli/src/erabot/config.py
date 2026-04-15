"""Env-driven configuration for the erabot CLI."""

from __future__ import annotations

import os
from dataclasses import dataclass


DEFAULT_API_URL = "https://api.erabot.ai"


@dataclass
class Config:
    api_url: str
    api_key: str | None

    @classmethod
    def from_env(cls) -> "Config":
        return cls(
            api_url=os.environ.get("ERABOT_API_URL", DEFAULT_API_URL),
            api_key=os.environ.get("ERABOT_API_KEY"),
        )
