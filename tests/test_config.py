# tests/test_config.py
from src.core.config import env_flag


def test_flag_defaults_to_false(monkeypatch):
    monkeypatch.delenv("USE_LOCAL_MODEL", raising=False)   # monkeypatch undoes changes after the test
    assert env_flag("USE_LOCAL_MODEL") is False


def test_flag_accepts_true_in_any_case(monkeypatch):
    monkeypatch.setenv("USE_LOCAL_MODEL", "True")
    assert env_flag("USE_LOCAL_MODEL") is True


def test_flag_treats_other_text_as_false(monkeypatch):
    monkeypatch.setenv("USE_LOCAL_MODEL", "banana")
    assert env_flag("USE_LOCAL_MODEL") is False