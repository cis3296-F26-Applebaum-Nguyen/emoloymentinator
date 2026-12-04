# tests/test_ai_text.py
import pytest

from src.core.ai_text import extract_json_text


def test_plain_json_is_unchanged():
    assert extract_json_text('{"a": 1}') == '{"a": 1}'


def test_removes_code_fences():
    assert extract_json_text('```json\n{"a": 1}\n```') == '{"a": 1}'


def test_removes_think_block():
    # Note the braces INSIDE the reasoning: they must not confuse the result
    reply = '<think>The user wants {nurse} jobs...</think>\n{"a": 1}'
    assert extract_json_text(reply) == '{"a": 1}'


def test_handles_closing_tag_only():
    # Some chat templates add the opening tag themselves, so only the closing tag appears
    assert extract_json_text('some reasoning</think>{"a": 1}') == '{"a": 1}'


def test_ignores_text_around_json():
    assert extract_json_text('Here you go: {"a": 1} Hope it helps!') == '{"a": 1}'


def test_unfinished_thinking_raises():
    with pytest.raises(ValueError):
        extract_json_text("<think>still working on it")