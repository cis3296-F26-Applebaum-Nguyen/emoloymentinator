# src/core/ai_text.py
"""Cleans up raw text from an AI model so it can be parsed as JSON."""


def extract_json_text(reply_text: str) -> str:
    text = reply_text

    # If the model started reasoning but never finished, there's no answer to use.
    # ValueError is what the parsers already retry on.
    if "<think>" in text and "</think>" not in text:
        raise ValueError("AI reply ended while still thinking")

    # 1. Drop the reasoning. The real answer comes after the LAST "</think>".
    #    Splitting on the closing tag (instead of matching a full <think>...</think>
    #    pair) also works when the opening tag is missing.
    if "</think>" in text:
        text = text.rsplit("</think>", 1)[1]

    # 2. Remove markdown code fences
    text = text.replace("```json", "").replace("```", "")

    # 3. Keep only the part from the first "{" to the last "}", in case the model
    #    added a sentence before or after the JSON
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end > start:
        text = text[start:end + 1]

    return text.strip()