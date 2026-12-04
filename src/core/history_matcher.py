"""AI-assisted matching of previously retrieved job listings."""

import json

from datetime import datetime, timezone
from pathlib import Path

from .ai_client import ask_ai

SYSTEM_PROMPT = (
    Path(__file__).parent
    / "prompts"
    / "history_matcher_prompt.txt"
).read_text(encoding="utf-8")

DESCRIPTION_LIMIT = 1000


class HistoryMatchError(Exception):
    """Historical job matching could not be completed."""


def deduplicate_candidates(
    candidates: list[dict],
) -> list[dict]:
    """Keep the most recent snapshot of each known posting."""

    ordered = sorted(
        candidates,
        key=lambda candidate: (
            candidate["retrieved_at"],
            candidate["job_id"],
        ),
        reverse=True,
    )

    seen_ids = set()
    seen_urls = set()
    unique = []

    for candidate in ordered:
        job_id = candidate["job_id"]
        job = candidate["job"]

        url = job.url.strip() if job.url else None

        if job_id in seen_ids:
            continue

        if url and url in seen_urls:
            continue

        seen_ids.add(job_id)

        if url:
            seen_urls.add(url)

        unique.append(candidate)

    return unique


def build_matching_prompt(
    query: str,
    candidates: list[dict],
) -> str:
    """Construct the AI prompt using historical job data."""

    payload = {
        "query": query,
        "current_date": datetime.now(timezone.utc).date().isoformat(),
        "candidates": [],
    }

    for candidate in candidates:
        job = candidate["job"]

        payload["candidates"].append({
            "job_id": candidate["job_id"],
            "title": job.title,
            "company": job.company,
            "location": job.location,
            "is_remote": job.is_remote,
            "site": job.site,
            "date_posted": job.date_posted,
            "retrieved_at": candidate["retrieved_at"],
            "description": (
                job.description[:DESCRIPTION_LIMIT]
                if job.description
                else None
            ),
        })

    return (
        f"{SYSTEM_PROMPT}\n\n"
        f"INPUT DATA:\n"
        f"{json.dumps(payload, ensure_ascii=False)}"
    )


def validate_matching_response(
    response: str,
    candidates: list[dict],
) -> list[dict]:
    """Validate AI-selected IDs against the supplied candidates."""

    if not isinstance(response, str):
        raise HistoryMatchError(
            "AI returned an invalid response."
        )

    cleaned = response.strip()

    if cleaned.startswith("```") and cleaned.endswith("```"):
        cleaned = cleaned[3:-3].strip()

        if cleaned.startswith("json"):
            cleaned = cleaned[4:].strip()

    try:
        data = json.loads(cleaned)

    except ValueError as error:
        raise HistoryMatchError(
            "AI returned invalid JSON."
        ) from error

    if not isinstance(data, dict):
        raise HistoryMatchError(
            "Matching response must be a JSON object."
        )

    if set(data) != {"matching_job_ids"}:
        raise HistoryMatchError(
            "Matching response contains unexpected fields."
        )

    matching_ids = data["matching_job_ids"]

    if not isinstance(matching_ids, list):
        raise HistoryMatchError(
            "Matching job IDs must be a list."
        )

    candidate_map = {
        candidate["job_id"]: candidate
        for candidate in candidates
    }

    selected_ids = set()

    for job_id in matching_ids:
        if type(job_id) is not int:
            raise HistoryMatchError(
                "Matching job IDs must be integers."
            )

        if job_id not in candidate_map:
            raise HistoryMatchError(
                "AI returned an unknown job ID."
            )

        selected_ids.add(job_id)

    return [
        candidate
        for candidate in candidates
        if candidate["job_id"] in selected_ids
    ]


def match_historical_jobs(
    query: str,
    candidates: list[dict],
    ai_fn=ask_ai,
) -> list[dict]:
    """Identify historical jobs relevant to the current query."""

    if not query.strip() or not candidates:
        return []

    unique_candidates = deduplicate_candidates(candidates)

    prompt = build_matching_prompt(
        query,
        unique_candidates,
    )

    try:
        response = ai_fn(prompt)

    except Exception as error:
        raise HistoryMatchError(
            "AI historical matching request failed."
        ) from error

    return validate_matching_response(
        response,
        unique_candidates,
    )