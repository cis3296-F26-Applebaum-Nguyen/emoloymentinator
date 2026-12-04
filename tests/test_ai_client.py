from types import SimpleNamespace
from unittest.mock import Mock

from src.core.ai_client import Provider, ask_ai, default_providers


def test_default_providers_adds_local_provider_last():
    providers = default_providers("qwen3.5:4b", "http://localhost:11434/")

    local = providers[-1]
    assert local.name == "local"
    assert local.base_url == "http://localhost:11434/v1"
    assert local.api_key == "ollama"
    assert local.model == "qwen3.5:4b"
    assert local.timeout == 300


def test_ask_ai_falls_back_to_local_provider(monkeypatch):
    unavailable = SimpleNamespace(
        chat=SimpleNamespace(
            completions=SimpleNamespace(
                create=Mock(side_effect=ValueError("provider unavailable"))
            )
        )
    )
    available = SimpleNamespace(
        chat=SimpleNamespace(
            completions=SimpleNamespace(
                create=Mock(return_value=SimpleNamespace(
                    choices=[SimpleNamespace(
                        message=SimpleNamespace(content="local response")
                    )]
                ))
            )
        )
    )
    openai = Mock(side_effect=[unavailable, available])
    monkeypatch.setattr("src.core.ai_client.OpenAI", openai)
    providers = [
        Provider("cloud", "https://example.invalid/v1", "key", "cloud-model"),
        Provider("local", "http://localhost:11434/v1", "ollama", "local-model"),
    ]

    assert ask_ai("prompt", providers=providers) == "local response"
    assert openai.call_count == 2