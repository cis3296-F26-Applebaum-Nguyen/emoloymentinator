import json

from datetime import datetime, timezone
from unittest.mock import Mock

import pytest

from src.core.history_matcher import (
    DESCRIPTION_LIMIT,
    HistoryMatchError,
    deduplicate_candidates,
    build_matching_prompt,
    validate_matching_response,
    match_historical_jobs,
)
from src.core.models import JobPosting


def make_candidate(
    job_id,
    title="Python Developer",
    company="Acme",
    url=None,
    retrieved_at="2026-12-01T12:00:00+00:00",
    **job_fields,
):
    return {
        "job_id": job_id,
        "job": JobPosting(
            title=title,
            company=company,
            url=url,
            **job_fields,
        ),
        "retrieved_at": retrieved_at,
    }


# Candidate deduplication


def test_deduplicate_repeated_job_ids():
    candidate = make_candidate(1)

    result = deduplicate_candidates(
        [candidate, candidate]
    )

    assert result == [candidate]


def test_deduplicate_repeated_urls():
    older = make_candidate(
        1,
        url="https://example.com/job/1",
        retrieved_at="2026-12-01T12:00:00+00:00",
        is_remote=True,
    )

    newer = make_candidate(
        2,
        url="https://example.com/job/1",
        retrieved_at="2026-12-03T12:00:00+00:00",
        is_remote=False,
    )

    result = deduplicate_candidates(
        [older, newer]
    )

    assert result == [newer]
    assert result[0]["job"].is_remote is False


def test_distinct_urls_remain_separate():
    first = make_candidate(
        1,
        url="https://example.com/job/1",
    )

    second = make_candidate(
        2,
        url="https://example.com/job/2",
    )

    result = deduplicate_candidates(
        [first, second]
    )

    assert len(result) == 2
    assert first in result
    assert second in result


def test_candidates_without_urls_remain_separate():
    first = make_candidate(1)
    second = make_candidate(2)

    result = deduplicate_candidates(
        [first, second]
    )

    assert len(result) == 2
    assert first in result
    assert second in result


# Prompt construction


def test_matching_prompt_contains_candidate_information():
    candidate = make_candidate(
        1,
        title="Lead Python Developer",
        company="Acme",
        location="Philadelphia",
        site="indeed",
        description="Python experience required.",
    )

    query = "Python developer in Philadelphia"

    prompt = build_matching_prompt(
        query, [candidate]
    )

    payload = json.loads(
        prompt.split("INPUT DATA:\n", 1)[1]
    )

    assert payload["query"] == query
    assert len(payload["candidates"]) == 1

    job = payload["candidates"][0]

    assert job["job_id"] == 1
    assert job["title"] == "Lead Python Developer"
    assert job["company"] == "Acme"
    assert job["location"] == "Philadelphia"
    assert job["site"] == "indeed"
    assert job["description"] == (
        "Python experience required."
    )


def test_matching_prompt_preserves_status_and_dates():
    candidates = [
        make_candidate(
            1,
            is_remote=True,
            date_posted="2026-11-30",
        ),
        make_candidate(
            2,
            is_remote=False,
        ),
        make_candidate(
            3,
            is_remote=None,
        ),
    ]

    before = datetime.now(timezone.utc).date().isoformat()

    prompt = build_matching_prompt(
        "Remote Python developer",
        candidates,
    )

    after = datetime.now(timezone.utc).date().isoformat()

    payload = json.loads(
        prompt.split("INPUT DATA:\n", 1)[1]
    )

    jobs = payload["candidates"]

    assert jobs[0]["is_remote"] is True
    assert jobs[1]["is_remote"] is False
    assert jobs[2]["is_remote"] is None

    assert jobs[0]["date_posted"] == "2026-11-30"
    assert jobs[0]["retrieved_at"] == (
        candidates[0]["retrieved_at"]
    )

    assert payload["current_date"] in (before, after)


def test_matching_prompt_limits_description_length():
    description = "A" * (DESCRIPTION_LIMIT + 500)

    candidate = make_candidate(
        1,
        description=description,
    )

    prompt = build_matching_prompt(
        "Python developer",
        [candidate],
    )

    payload = json.loads(
        prompt.split("INPUT DATA:\n", 1)[1]
    )

    submitted_description = (
        payload["candidates"][0]["description"]
    )

    assert len(submitted_description) == DESCRIPTION_LIMIT

    assert submitted_description == (
        description[:DESCRIPTION_LIMIT]
    )

    # The original stored description remains unchanged.
    assert candidate["job"].description == description


def test_matching_prompt_excludes_unnecessary_information():
    candidate = make_candidate(
        1,
        url="https://example.com/job/1",
    )

    candidate["user_id"] = 12345

    prompt = build_matching_prompt(
        "Python developer",
        [candidate],
    )

    payload = json.loads(
        prompt.split("INPUT DATA:\n", 1)[1]
    )

    job = payload["candidates"][0]

    assert "url" not in job
    assert "user_id" not in job
    assert "user_id" not in payload


# AI response validation


def test_valid_matching_identifiers():
    first = make_candidate(1)
    second = make_candidate(2)
    third = make_candidate(3)

    response = '{"matching_job_ids": [3, 1]}'

    result = validate_matching_response(
        response,
        [first, second, third],
    )

    assert result == [first, third]

    # Return original candidates, not reconstructed jobs.
    assert result[0] is first
    assert result[1] is third


def test_empty_matching_response():
    response = '{"matching_job_ids": []}'

    result = validate_matching_response(
        response,
        [make_candidate(1)],
    )

    assert result == []


def test_duplicate_matching_identifiers():
    candidate = make_candidate(1)

    response = '{"matching_job_ids": [1, 1, 1]}'

    result = validate_matching_response(
        response,
        [candidate],
    )

    assert result == [candidate]


def test_unknown_matching_identifier():
    response = '{"matching_job_ids": [1, 999]}'

    with pytest.raises(
        HistoryMatchError,
        match="unknown job ID",
    ):
        validate_matching_response(
            response,
            [make_candidate(1)],
        )


def test_string_matching_identifier():
    response = '{"matching_job_ids": ["1"]}'

    with pytest.raises(
        HistoryMatchError,
        match="must be integers",
    ):
        validate_matching_response(
            response,
            [make_candidate(1)],
        )


def test_boolean_matching_identifier():
    response = '{"matching_job_ids": [true]}'

    with pytest.raises(
        HistoryMatchError,
        match="must be integers",
    ):
        validate_matching_response(
            response,
            [make_candidate(1)],
        )


def test_malformed_matching_json():
    response = '{"matching_job_ids": [1'

    with pytest.raises(
        HistoryMatchError,
        match="invalid JSON",
    ):
        validate_matching_response(
            response,
            [make_candidate(1)],
        )


@pytest.mark.parametrize(
    "response",
    [
        None,
        "",
        "[]",
        "null",
        "{}",
        '{"matching_job_ids": 1}',
        '{"matching_job_ids": null}',
        '{"matching_job_ids": [1.0]}',
        '{"matching_job_ids": [1], "extra": true}',
    ],
)
def test_invalid_matching_response_structure(response):
    with pytest.raises(HistoryMatchError):
        validate_matching_response(
            response,
            [make_candidate(1)],
        )


def test_markdown_wrapped_matching_json():
    candidate = make_candidate(1)

    response = (
        "```json\n"
        '{"matching_job_ids": [1]}\n'
        "```"
    )

    result = validate_matching_response(
        response,
        [candidate],
    )

    assert result == [candidate]


# Historical matching workflow


def test_empty_history_skips_ai():
    ai = Mock()

    result = match_historical_jobs(
        "Python developer",
        [],
        ai_fn=ai,
    )

    assert result == []
    ai.assert_not_called()


def test_blank_query_skips_ai():
    ai = Mock()

    result = match_historical_jobs(
        "   ",
        [make_candidate(1)],
        ai_fn=ai,
    )

    assert result == []
    ai.assert_not_called()


def test_successful_matching_uses_one_ai_invocation():
    first = make_candidate(1)
    second = make_candidate(2)

    ai = Mock(
        return_value='{"matching_job_ids": [2]}'
    )

    result = match_historical_jobs(
        "Python developer",
        [first, second],
        ai_fn=ai,
    )

    assert result == [second]
    assert result[0] is second

    ai.assert_called_once()


def test_ai_receives_deduplicated_candidates():
    older = make_candidate(
        1,
        url="https://example.com/job/1",
        retrieved_at="2026-12-01T12:00:00+00:00",
    )

    newer = make_candidate(
        2,
        url="https://example.com/job/1",
        retrieved_at="2026-12-03T12:00:00+00:00",
    )

    ai = Mock(
        return_value='{"matching_job_ids": [2]}'
    )

    result = match_historical_jobs(
        "Python developer",
        [older, newer],
        ai_fn=ai,
    )

    ai.assert_called_once()

    prompt = ai.call_args.args[0]

    payload = json.loads(
        prompt.split("INPUT DATA:\n", 1)[1]
    )

    assert len(payload["candidates"]) == 1
    assert payload["candidates"][0]["job_id"] == 2

    assert result == [newer]


def test_ai_failure_raises_history_match_error():
    ai = Mock(
        side_effect=RuntimeError(
            "Simulated AI request failure"
        )
    )

    with pytest.raises(
        HistoryMatchError,
        match="AI historical matching request failed",
    ):
        match_historical_jobs(
            "Python developer",
            [make_candidate(1)],
            ai_fn=ai,
        )

    ai.assert_called_once()