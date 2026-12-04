# tests/test_local_model.py
from unittest.mock import MagicMock, patch

import requests

from src.core.local_model import local_model_status


def fake_tags_response(model_names):
    # Builds a stand-in for what requests.get returns
    response = MagicMock()
    response.json.return_value = {"models": [{"name": name} for name in model_names]}
    return response


def test_no_server():
    # Make requests.get raise a connection error, like Ollama isn't running
    with patch("src.core.local_model.requests.get", side_effect=requests.ConnectionError):
        assert local_model_status() == "no_server"


def test_no_model():
    with patch("src.core.local_model.requests.get", return_value=fake_tags_response([])):
        assert local_model_status() == "no_model"


def test_ready():
    with patch("src.core.local_model.requests.get",
               return_value=fake_tags_response(["qwen3.5:4b"])):
        assert local_model_status() == "ready"