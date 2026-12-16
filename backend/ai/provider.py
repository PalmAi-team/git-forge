"""Streaming client for OpenAI-compatible chat-completion APIs."""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from typing import Any

import httpx

from .config import AIConfig

CONNECT_TIMEOUT = 10.0
READ_TIMEOUT = 120.0


class AIProviderError(RuntimeError):
    """Raised when the configured OpenAI-compatible provider cannot respond."""


def _setup_instructions(config: AIConfig, status_code: int | None = None) -> str:
    if status_code in {401, 403}:
        return "Check AI_API_KEY and confirm that the key can access AI_MODEL."
    if "localhost" in config.base_url or "127.0.0.1" in config.base_url:
        return (
            "Start Ollama with `ollama serve`, then run "
            f"`ollama pull {config.model}`. In Docker, use "
            "`http://ollama:11434/v1` for the Compose Ollama service or "
            "`http://host.docker.internal:11434/v1` for host Ollama."
        )
    return (
        "Check that AI_BASE_URL is reachable, AI_API_KEY is valid, and AI_MODEL "
        "is available from the configured OpenAI-compatible provider."
    )


async def check_provider(config: AIConfig) -> dict[str, Any]:
    timeout = httpx.Timeout(READ_TIMEOUT, connect=CONNECT_TIMEOUT)
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await client.get(
                config.models_url,
                headers={"Authorization": f"Bearer {config.api_key}"},
            )
        if response.is_success:
            available_models: list[str] = []
            try:
                body = response.json()
                available_models = [
                    item["id"]
                    for item in body.get("data", [])
                    if isinstance(item, dict) and isinstance(item.get("id"), str)
                ]
            except (ValueError, AttributeError):
                pass
            model_available = (
                config.model in available_models if available_models else None
            )
            setup_instructions = None
            if model_available is False:
                setup_instructions = (
                    f"The provider is reachable but does not list {config.model}. "
                    f"Pull or enable that model, for example `ollama pull {config.model}`."
                )
            return {
                "status": "online",
                "model": config.model,
                "model_available": model_available,
                "base_url": config.base_url,
                "setup_instructions": setup_instructions,
            }
        return {
            "status": "offline",
            "model": config.model,
            "model_available": False,
            "base_url": config.base_url,
            "setup_instructions": _setup_instructions(config, response.status_code),
        }
    except httpx.HTTPError:
        return {
            "status": "offline",
            "model": config.model,
            "model_available": None,
            "base_url": config.base_url,
            "setup_instructions": _setup_instructions(config),
        }


async def stream_chat(
    config: AIConfig, messages: list[dict[str, str]]
) -> AsyncIterator[str]:
    timeout = httpx.Timeout(READ_TIMEOUT, connect=CONNECT_TIMEOUT)
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            async with client.stream(
                "POST",
                config.chat_completions_url,
                headers={"Authorization": f"Bearer {config.api_key}"},
                json={
                    "model": config.model,
                    "messages": messages,
                    "stream": True,
                },
            ) as response:
                if not response.is_success:
                    raise AIProviderError(
                        f"AI provider returned HTTP {response.status_code}."
                    )
                async for line in response.aiter_lines():
                    if not line.startswith("data:"):
                        continue
                    payload = line[5:].strip()
                    if payload == "[DONE]":
                        return
                    try:
                        chunk = json.loads(payload)
                    except json.JSONDecodeError:
                        continue
                    if "error" in chunk:
                        raise AIProviderError("AI provider reported a generation error.")
                    choices = chunk.get("choices")
                    if not isinstance(choices, list) or not choices:
                        continue
                    delta = choices[0].get("delta", {})
                    token = delta.get("content") if isinstance(delta, dict) else None
                    if isinstance(token, str) and token:
                        yield token
    except AIProviderError:
        raise
    except httpx.HTTPError as exc:
        raise AIProviderError("The configured AI provider could not be reached.") from exc
