"""OpenAI-compatible provider configuration."""

from __future__ import annotations

from dataclasses import dataclass
import os
from urllib.parse import urlsplit


@dataclass(frozen=True)
class AIConfig:
    base_url: str = "http://localhost:11434/v1"
    api_key: str = "ollama"
    model: str = "qwen2.5-coder:7b"

    @classmethod
    def from_environment(cls) -> AIConfig:
        config = cls(
            base_url=os.environ.get(
                "AI_BASE_URL", "http://localhost:11434/v1"
            ).rstrip("/"),
            api_key=os.environ.get("AI_API_KEY", "ollama"),
            model=os.environ.get("AI_MODEL", "qwen2.5-coder:7b"),
        )
        parsed = urlsplit(config.base_url)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise ValueError("AI_BASE_URL must be an absolute HTTP or HTTPS URL")
        if parsed.username or parsed.password or parsed.query or parsed.fragment:
            raise ValueError(
                "AI_BASE_URL must not contain credentials, a query, or a fragment"
            )
        if not config.api_key or not config.model:
            raise ValueError("AI_API_KEY and AI_MODEL must not be empty")
        return config

    @property
    def models_url(self) -> str:
        return f"{self.base_url}/models"

    @property
    def chat_completions_url(self) -> str:
        return f"{self.base_url}/chat/completions"
