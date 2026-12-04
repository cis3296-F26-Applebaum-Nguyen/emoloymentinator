from .models import JobPosting

def build_resume_review_prompt(job: JobPosting, resume_text: str) -> str:
    if not resume_text.strip():
        raise ValueError("Resume text cannot be empty")

    return f"""Compare this resume with this job posting.
- matches: qualifications shown in both the resume and job
- not_found: job requirements not shown in the resume
- suggestions: exactly two specific ways to improve the resume for this job
Do not invent experience or claim the person lacks a skill just because it is not listed.

<job_posting>
Title: {job.title}
Company: {job.company}
Description: {job.description or "No description provided."}
</job_posting>

<resume>
{resume_text.strip()}
</resume>
"""