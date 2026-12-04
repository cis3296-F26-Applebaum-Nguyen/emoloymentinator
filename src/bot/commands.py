"""Handles Discord slash command behavior."""

import logging
from asyncio import to_thread
from collections.abc import Callable

from discord.errors import NotFound
from ..core.resume_review import review_resume

from ..core.job_search import JobSearchError, search_jobs_async
from ..core.location import location_notice
from ..core.models import JobPosting, JobReview
from ..core.query_parser import SearchParseError, parse_search_request
from ..core.result_store import (
    InvalidJobNumberError,
    NoSearchResultsError,
    get_job,
)
from .formatting import DISCORD_MESSAGE_LIMIT, format_job_review, split_message
from .views import JobListView, SearchHistoryView, HistoricalMatchView, thumbnail_file


def fake_review(job: JobPosting) -> JobReview:
    return JobReview(
        summary=f"Review of {job.title} at {job.company}",
        tips=["Review the responsibilities carefully."],
    )


def build_review_message(
    user_id: int,
    number: int,
    review_fn: Callable[[JobPosting], JobReview | str] = fake_review,
) -> str:
    try:
        job = get_job(user_id, number)
    except NoSearchResultsError:
        return "You haven't searched yet. Use /search first, then /review <number>."
    except InvalidJobNumberError as error:
        return f"Job {error.number} isn't in your list. Pick a number from 1 to {error.total}."

    try:
        answer = review_fn(job)
    except Exception as error:
        return f"I couldn't complete that review: {error}"
    message = format_job_review(answer) if isinstance(answer, JobReview) else answer
    if len(message) > DISCORD_MESSAGE_LIMIT:
        message = split_message(message)[0]
    return message

async def handle_search(
    interaction,
    query: str,
    parse_fn=parse_search_request,
    search_fn=search_jobs_async,
    save_fn=None,
    save_history_fn=None,
    historical_candidates_getter=None,
    history_match_fn=None,
    review_fn: Callable[[JobPosting], JobReview | str] | None = None,
) -> None:
    if not query.strip():
        await interaction.response.send_message(
            "Please provide a job search query."
        )
        return

    query = query.strip()

    await interaction.response.send_message("Working on it...")

    matches = []

    if (
        historical_candidates_getter is not None
        and history_match_fn is not None
    ):
        try:
            candidates = await to_thread(
                historical_candidates_getter,
                interaction.user.id,
            )

            if candidates:
                matches = await to_thread(
                    history_match_fn,
                    query,
                    candidates,
                )

        except Exception:
            logging.getLogger(__name__).exception(
                "Historical job matching failed. "
                "Proceeding with a fresh search."
            )

    if matches:
        async def fresh_search_callback(button_interaction):
            await button_interaction.followup.send(
                "Working on a fresh search...",
                ephemeral=True,
            )

            await perform_fresh_search(
                button_interaction,
                query,
                parse_fn=parse_fn,
                search_fn=search_fn,
                save_fn=save_fn,
                save_history_fn=save_history_fn,
                review_fn=review_fn,
            )

        view = HistoricalMatchView(
            matches,
            interaction.user.id,
            save_fn,
            fresh_search_callback,
        )

        view.message = await interaction.followup.send(
            f"We found **{len(matches)} potentially relevant "
            "job listing(s)** in your recent search history.\n\n"
            "Would you like to view these listings or "
            "perform a fresh search?\n\n"
            "Previously retrieved listings may no longer be active.",
            view=view,
            ephemeral=True,
            wait=True,
        )

        return

    await perform_fresh_search(
        interaction,
        query,
        parse_fn=parse_fn,
        search_fn=search_fn,
        save_fn=save_fn,
        save_history_fn=save_history_fn,
        review_fn=review_fn,
    )


async def perform_fresh_search(
    interaction,
    query: str,
    parse_fn=parse_search_request,
    search_fn=search_jobs_async,
    save_fn=None,
    save_history_fn=None,
    review_fn=None,
) -> None:
    """Perform a fresh search without historical matching."""

    try:
        request = await to_thread(parse_fn, query.strip())
        jobs = await search_fn(request)

    except SearchParseError as error:
        await interaction.followup.send(str(error))
        return

    except JobSearchError as error:
        await interaction.followup.send(
            f"Job search is unavailable: {error}"
        )
        return
    
    except Exception:
        logging.getLogger(__name__).exception("Unexpected job search error")
        await interaction.followup.send(
            "I couldn't complete that search. Please try again."
        )
        return

    if not jobs:
        await interaction.followup.send(
            "No jobs found. Try a different search."
        )
        return

    if save_fn is not None:
        save_fn(interaction.user.id, jobs)

    if save_history_fn is not None:
        try:
            await to_thread(
                save_history_fn,
                interaction.user.id,
                request,
                jobs,
            )

        except Exception:
            logging.getLogger(__name__).exception(
                "Failed to save job search history."
            )

    notice = location_notice(request, jobs)

    if notice:
        await interaction.followup.send(notice)

    view = JobListView(jobs, interaction.user.id, query=query, review_fn=review_fn)
    view.message = await interaction.followup.send(view=view, file=thumbnail_file())


async def handle_review(
    interaction,
    number: int,
    review_fn: Callable[[JobPosting], JobReview | str] = fake_review,
) -> None:
    try:
        await interaction.response.defer()
        await interaction.followup.send("Working on it...")
    except NotFound as error:
        if error.code == 10062:
            return
        raise

    message = await to_thread(
        build_review_message,
        interaction.user.id,
        number,
        review_fn,
    )
    for piece in split_message(message):
        try:
            await interaction.followup.send(piece)
        except NotFound as error:
            if error.code == 10062:
                return
            raise
async def handle_resume_review(
    interaction,
    number: int,
    resume_text: str,
    review_fn=review_resume,
) -> None:
    if not resume_text.strip():
        await interaction.response.send_message(
            "Please provide your resume text.", ephemeral=True
        )
        return

    await interaction.response.defer(ephemeral=True)

    try:
        job = get_job(interaction.user.id, number)
    except NoSearchResultsError:
        await interaction.followup.send(
            "Use /search first, then choose a job number.", ephemeral=True
        )
        return
    except InvalidJobNumberError as error:
        await interaction.followup.send(
            f"Pick a job number from 1 to {error.total}.", ephemeral=True
        )
        return

    try:
        result = await to_thread(review_fn, job, resume_text)
    except Exception:
        await interaction.followup.send(
            "I couldn't review the resume. Please try again.", ephemeral=True
        )
        return

    message = (
        "**Matches:** " + ", ".join(result["matches"]) + "\n"
        "**Not found in resume:** " + ", ".join(result["not_found"]) + "\n"
        "**Suggestions:**\n"
        + "\n".join(f"- {tip}" for tip in result["suggestions"])
    )
    for piece in split_message(message):
        await interaction.followup.send(piece, ephemeral=True)
async def handle_history(
    interaction,
    history_getter=None,
    history_jobs_getter=None,
    save_fn=None,
) -> None:
    await interaction.response.defer(ephemeral=True)

    if history_getter is None or history_jobs_getter is None:
        await interaction.followup.send(
            "Search history is currently unavailable.",
            ephemeral=True,
        )
        return

    try:
        history = await to_thread(
            history_getter,
            interaction.user.id,
        )
    except Exception:
        logging.getLogger(__name__).exception(
            "Failed to retrieve search history."
        )
        await interaction.followup.send(
            "Unable to retrieve your search history. Please try again.",
            ephemeral=True,
        )
        return

    if not history:
        await interaction.followup.send(
            "You have no saved searches. Use /search to get started.",
            ephemeral=True,
        )
        return

    view = SearchHistoryView(
        history,
        interaction.user.id,
        history_jobs_getter,
        save_fn,
    )

    view.message = await interaction.followup.send(
        f"**Your Search History**\n"
        f"You have {len(history)} saved search(es).\n"
        "Select a previous search to retrieve its job listings.",
        view=view,
        ephemeral=True,
        wait=True,
    )