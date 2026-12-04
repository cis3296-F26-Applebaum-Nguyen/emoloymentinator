"""
Communicates with the AI API.
Sends prompts, receives responses, and handles API errors.
"""

import logging
import os
from dataclasses import dataclass

from openai import OpenAI, OpenAIError

log = logging.getLogger(__name__)

@dataclass
class Provider:
    name: str
    base_url: str
    api_key: str | None
    model: str
    timeout: float = 30

def default_providers(
    local_model: str | None = None,
    local_ai_url: str | None = None,
) -> list[Provider]:
    providers = [
        Provider("groq", "https://api.groq.com/openai/v1",
                 os.getenv("GROQ_API_KEY"),
                 os.getenv("GROQ_MODEL", "Qwen/Qwen3.8-27B")),
        Provider("gemini", "https://generativelanguage.googleapis.com/v1beta/openai/",
                 os.getenv("GEMINI_API_KEY"),
                 os.getenv("AI_MODEL", "gemma-4-26b-a4b-it")),
        Provider("openrouter", "https://openrouter.ai/api/v1",
                 os.getenv("OPENROUTER_API_KEY"),
                 os.getenv("OPENROUTER_MODEL", "liquid/lfm-3-1.7b:free"))
    ]

    if local_model and local_ai_url:
        base_url = local_ai_url.rstrip("/")
        if not base_url.endswith("/v1"):
            base_url += "/v1"
        providers.append(
            Provider("local", base_url, "ollama", local_model, timeout=300)
        )

    return providers


class AllProvidersFailed(RuntimeError):
    """Every provider in the chain failed."""

def ask_ai(prompt: str, providers: list[Provider] | None = None) -> str:
    providers = default_providers() if providers is None else providers
    failures = []

    for p in providers:
        if not p.api_key:
            failures.append(f"{p.name}: no API key")
            continue

        client = OpenAI(base_url=p.base_url, api_key=p.api_key, timeout=p.timeout, max_retries=1)

        try:
            response = client.chat.completions.create(
                model=p.model,
                messages=[{"role": "user", "content": prompt}],
            )
            text = response.choices[0].message.content
            if not text:
                raise ValueError("empty response")
            log.info("Answered by %s", p.name)
            return text
        except (OpenAIError, ValueError) as error:
            log.warning("%s has failed: %s", p.name, error)
            failures.append(f"{p.name}: {error}")

    raise AllProvidersFailed("; ".join(failures))