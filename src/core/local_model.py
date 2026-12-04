"""Helpers for the local AI model that runs through Ollama.

The user installs Ollama themselves (see the setup guide). This module handles
everything after that: checking the setup, downloading the model, loading it.
It has no Discord code, so it belongs in core/.
"""

import json
import requests

OLLAMA_URL = "http://localhost:11434"   # in Docker, this becomes the host's address instead


def make_local_ai(model="qwen3.5:4b", host=OLLAMA_URL):
    """Returns a function: prompt text in, model reply text out."""

    def ask(prompt: str) -> str:
        reply = requests.post(
            f"{host}/api/chat",
            json={
                "model": model,
                "messages": [{"role": "user", "content": prompt}],
                "stream": False,
                "think": False,                  # skip the reasoning block
                "options": {"temperature": 0, "num_ctx": 4096},
                "keep_alive": "30m",
            },
            timeout=300,                         # CPU models can be slow
        )
        reply.raise_for_status()
        return reply.json()["message"]["content"]

    return ask


def local_model_status(model="qwen3.5:4b", host=OLLAMA_URL) -> str:
    """Returns 'ready', 'no_server', or 'no_model' so the app can show the right help."""
    try:
        tags = requests.get(f"{host}/api/tags", timeout=5).json()
    except requests.RequestException:
        return "no_server"                      # Ollama isn't installed, or isn't running

    installed = [m["name"] for m in tags.get("models", [])]
    return "ready" if model in installed else "no_model"


# One friendly message per problem status. The GUI can show these next to a
# "Test connection" button.
HELP = {
    "no_server": (
        "Ollama isn't running. Install it from ollama.com, open it, then try again. "
        "See the setup guide for details."
    ),
    "no_model": (
        "Ollama is running, but the model isn't downloaded yet. "
        "Download it now? (a few GB)"
    ),
}


def ensure_local_model(model="qwen3.5:4b", host=OLLAMA_URL) -> None:
    """Download the model if it isn't installed yet. Raises RuntimeError if Ollama isn't running."""
    status = local_model_status(model, host)
    if status == "no_server":
        raise RuntimeError(HELP["no_server"])
    if status == "ready":
        return                                   # already downloaded, nothing to do

    # The server streams progress as one JSON object per line
    print(f"Downloading {model} (this can take a few minutes)...")
    with requests.post(f"{host}/api/pull", json={"model": model},
                       stream=True, timeout=None) as reply:
        for line in reply.iter_lines():
            if line:
                print(json.loads(line).get("status", ""))


def preload_model(model="qwen3.5:4b", host=OLLAMA_URL) -> None:
    """Load the model into memory now, so the first real search isn't slow."""
    # As far as I know, a request with no prompt just loads the model
    requests.post(f"{host}/api/generate",
                  json={"model": model, "keep_alive": "30m"}, timeout=300)