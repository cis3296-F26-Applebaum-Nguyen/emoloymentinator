"""Runs the query-parser test cases against a local Ollama model.

Run it from the repository root (the folder that contains src/ and evals/):
    python -m evals.eval_parser
"""

import sys
import time

import requests

from evals.eval_cases import CASES
from src.core.local_model import HELP, local_model_status
from src.core.query_parser import SearchParseError, parse_search_request

MODEL = "qwen3.5:4b"
HOST = "http://localhost:11434"


def make_ollama_ai(model=MODEL, host=HOST):
    """Returns a function: prompt text in, model reply text out."""

    def ask(prompt: str) -> str:
        reply = requests.post(
            f"{host}/api/chat",
            json={
                "model": model,
                "messages": [{"role": "user", "content": prompt}],
                "stream": False,                 # one complete reply, not chunks
                "think": False,                  # skip the reasoning block
                "options": {
                    "temperature": 0,            # same input -> same output, so tests repeat
                    "num_ctx": 4096,             # context window: set it explicitly
                },
                "keep_alive": "30m",             # keep the model in memory between requests
            },
            timeout=300,                         # CPU models can be slow
        )
        reply.raise_for_status()
        return reply.json()["message"]["content"]

    return ask


def check(request, case):
    """Compare a parsed SearchRequest to a case. Returns a list of problems (empty = passed)."""
    problems = []

    # Exact checks for numbers, booleans, enums, and places
    for field, wanted in case.get("expect", {}).items():
        actual = getattr(request, field)
        if actual != wanted:
            problems.append(f"{field}: wanted {wanted!r}, got {actual!r}")

    # Loose check for free text: every key word must appear somewhere
    term = request.search_term.lower()
    for word in case.get("term_has", []):
        if word.lower() not in term:
            problems.append(f"search_term {request.search_term!r} is missing {word!r}")

    # Skills: compare case-insensitively
    have = [skill.lower() for skill in request.skills]
    for skill in case.get("skills_has", []):
        if skill.lower() not in have:
            problems.append(f"skills {request.skills!r} is missing {skill!r}")

    return problems


def run_case(case, ai_fn):
    """Run one case. Returns (problems, replies) where replies are the raw model outputs."""
    replies = []

    def recording_ai(prompt):
        # Same as ai_fn, but remembers every reply so we can show it when a case fails
        reply = ai_fn(prompt)
        replies.append(reply)
        return reply

    try:
        request = parse_search_request(case["query"], ai_fn=recording_ai)
        if case.get("expect_rejected"):
            problems = ["should have been rejected, but it was parsed"]
        else:
            problems = check(request, case)
    except SearchParseError as error:
        # SearchParseError means two different things: "not a job search" (what we want
        # for rejection cases) or "the AI's output was garbage twice" (always a failure).
        # The garbage message contains "couldn't understand", so we use it to tell them apart.
        real_rejection = "couldn't understand" not in str(error)
        if case.get("expect_rejected") and real_rejection:
            problems = []
        else:
            problems = [str(error)]
    except Exception as error:
        # Timeouts, connection problems, bugs: report them instead of crashing the whole run
        problems = [f"unexpected error: {error!r}"]

    return problems, replies


def evaluate(ai_fn):
    passed = 0
    total_start = time.perf_counter()

    for number, case in enumerate(CASES, start=1):
        start = time.perf_counter()
        problems, replies = run_case(case, ai_fn)
        seconds = time.perf_counter() - start

        if not problems:
            passed += 1
            print(f"[{number}/{len(CASES)}] PASS ({seconds:.1f}s): {case['query']}")
        else:
            print(f"[{number}/{len(CASES)}] FAIL ({seconds:.1f}s): {case['query']}")
            for problem in problems:
                print(f"     - {problem}")
            if replies:
                # The last raw reply is usually the most useful clue
                print(f"     last raw reply: {replies[-1][:300]!r}")

    average = (time.perf_counter() - total_start) / len(CASES)
    print(f"\n{passed}/{len(CASES)} passed, {average:.1f}s per query")


if __name__ == "__main__":
    # Make sure Ollama is running and the model is downloaded before testing
    status = local_model_status(MODEL, HOST)
    if status != "ready":
        print(HELP[status])
        sys.exit(1)

    ai = make_ollama_ai()
    print("Warming up the model (the first request loads it into memory)...")
    print("Raw warm-up reply:", repr(ai("Reply with exactly: OK")))
    print()
    evaluate(ai)