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

def default_providers() -> list[Provider]:
    #a list of the models we will use as a fallback chain
    return [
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

class AllProvidersFailed(RuntimeError):
    """Every provider in the chain failed."""

def ask_ai(prompt: str, providers: list[Provider] | None = None) ->str:
    providers = providers or default_providers()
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
                raise ValueError("empty reponse")
            log.info("Answered by %s", p.name)
            return text
        except (OpenAIError, ValueError) as error:
            log.warning("%s has failed: %s", p.name, error)
            failures.append(f"{p.name}: {error}")

    raise AllProvidersFailed("; ".join(failures))



"""
import time

from google import genai
from google.genai import errors


def ask_ai(prompt: str, client=None, api_key: str | None = None,
           model: str = "gemma-4-26b-a4b-it") -> str:
    if client is None:
        if not api_key:
            raise RuntimeError("GEMINI_API_KEY is not set")
        client = genai.Client(api_key=api_key)

    for attempt in range(2):
        time.sleep(6 if attempt == 0 else 12)

        try:
            response = client.models.generate_content(
                model=model,
                contents=prompt,
            )
        except errors.APIError as error:
            retryable = error.code in (429, 503, 504)
            if not retryable or attempt == 1:
                raise
            continue

        if not response.text:
            raise ValueError("AI returned an empty response")

        return response.text
    """