import pytest

from src.core.models import JobPosting
from src.core.resume_review import review_resume


def test_review_resume_with_fake_ai():
    job = JobPosting(
        title="Developer",
        company="Acme",
        description="Python and SQL required",
    )
    calls = []

    def fake_ai(prompt):
        calls.append(prompt)
        return (
            '{"matches":["Python"],"not_found":["SQL"],'
            '"suggestions":["Show a Python project",'
            '"Mention SQL work if you have it"]}'
        )

    result = review_resume(job, "I built Python projects", fake_ai)

    assert result["matches"] == ["Python"]
    assert result["not_found"] == ["SQL"]
    assert len(result["suggestions"]) == 2
    assert len(calls) == 1
    assert "I built Python projects" in calls[0]


def test_empty_resume_does_not_call_ai():
    job = JobPosting(title="Developer", company="Acme")
    calls = []

    def fake_ai(prompt):
        calls.append(prompt)
        return "{}"

    with pytest.raises(ValueError, match="Resume text cannot be empty"):
        review_resume(job, "  ", fake_ai)

    assert calls == []


def test_invalid_ai_answer_is_rejected():
    job = JobPosting(title="Developer", company="Acme")

    with pytest.raises(ValueError, match="exactly two suggestions"):
        review_resume(
            job,
            "I built Python projects",
            lambda prompt: (
                '{"matches":[],"not_found":[],"suggestions":["Only one"]}'
            ),
        )