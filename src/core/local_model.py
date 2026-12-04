# core/local_model.py
import requests


def local_model_status(model="qwen3.5:4b", host="http://localhost:11434") -> str:
    """Returns 'ready', 'no_server', or 'no_model' so the UI can show the right help."""
    try:
        tags = requests.get(f"{host}/api/tags", timeout=5).json()
    except requests.RequestException:
        return "no_server"                      # Ollama isn't installed, or isn't running
    installed = [m["name"] for m in tags.get("models", [])]
    return "ready" if model in installed else "no_model"


# One friendly message per status. In the GUI, these could appear next to a "Test connection" button.
HELP = {
    "no_server": "Ollama isn't running. Install it from ollama.com, open it, then try again. "
                 "See the setup guide for details.",
    "no_model": "Ollama is running, but the model isn't downloaded yet. "
                "Download it now? (a few GB)",
}