"""
Communicates with the AI API.
Sends prompts, receives responses, and handles API errors.
"""
 
import logging
import os
from dataclasses import dataclass
 
import requests
from openai import OpenAI, OpenAIError
 
from .local_model import make_local_ai
 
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
        Provider("anthropic", "https://api.anthropic.com/v1/",
                 os.getenv("ANTHROPIC_API_KEY"),
                 os.getenv("ANTHROPIC_MODEL", "claude-haiku-5-5")),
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
 
 
def call_provider(p: Provider, prompt: str) -> str:
    """Send the prompt to one provider and return its reply text."""
    if p.name == "local":
        # Ollama's native API lets us switch thinking off and set the context window,
        # which the OpenAI-compatible endpoint doesn't.
        host = p.base_url.removesuffix("/v1")
        return make_local_ai(p.model, host)(prompt)
 
    client = OpenAI(base_url=p.base_url, api_key=p.api_key, timeout=p.timeout, max_retries=1)
    response = client.chat.completions.create(
        model=p.model,
        messages=[{"role": "user", "content": prompt}],
    )
    return response.choices[0].message.content or ""
 
 
def ask_ai(prompt: str, providers: list[Provider] | None = None) -> str:
    providers = default_providers() if providers is None else providers
    failures = []
 
    for p in providers:
        if not p.api_key:
            failures.append(f"{p.name}: no API key")
            continue
 
        try:
            text = call_provider(p, prompt)
            if not text:
                raise ValueError("empty response")
            log.info("Answered by %s", p.name)
            return text
        # requests.RequestException covers the local model's network errors,
        # and KeyError covers a malformed reply from Ollama.
        except (OpenAIError, requests.RequestException, ValueError, KeyError) as error:
            log.warning("%s has failed: %s", p.name, error)
            failures.append(f"{p.name}: {error}")
 
    raise AllProvidersFailed("; ".join(failures))
 