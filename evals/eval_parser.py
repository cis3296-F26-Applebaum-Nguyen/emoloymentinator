# eval_parser.py
import time

from src.core.query_parser import parse_search_request, SearchParseError
from evals.eval_cases import CASES


def check(request, case):
    """Return a list of problems. An empty list means the case passed."""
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


def evaluate(ai_fn):
    passed = 0
    start = time.perf_counter()

    for case in CASES:
        try:
            request = parse_search_request(case["query"], ai_fn=ai_fn)
            if case.get("expect_rejected"):
                problems = ["should have been rejected, but it was parsed"]
            else:
                problems = check(request, case)
        except SearchParseError as error:
            # SearchParseError means two different things: "not a job search" (what we
            # want for rejection cases) or "AI output was garbage twice" (always a failure).
            # The garbage message contains "couldn't understand", so we use that to tell them apart.
            real_rejection = "couldn't understand" not in str(error)
            problems = [] if (case.get("expect_rejected") and real_rejection) else [str(error)]

        if not problems:
            passed += 1
        else:
            print(f"FAIL: {case['query']}")
            for problem in problems:
                print(f"   - {problem}")

    seconds = (time.perf_counter() - start) / len(CASES)
    print(f"{passed}/{len(CASES)} passed, {seconds:.1f}s per query")