"""Interactive job results UI built with Discord's v2 (layout) components."""

import logging
import math
from asyncio import to_thread
from collections.abc import Callable
from pathlib import Path

import discord

from ..core.models import JobPosting, JobReview
from .formatting import format_job_line, format_job_review, shorten, split_message

JOBS_PER_PAGE = 15
ACCENT_COLOR = discord.Color.blurple()
THUMBNAIL_PATH = Path(__file__).parent / "assets" / "thumbnail.png"


def thumbnail_file() -> discord.File:
    # The card's thumbnail points at "attachment://thumbnail.png", so every
    # message that sends a JobListView must attach this file.
    return discord.File(THUMBNAIL_PATH, filename=THUMBNAIL_PATH.name)


class JobListView(discord.ui.LayoutView):
    """One card listing a page of jobs, with paging buttons and a review picker."""

    def __init__(
        self,
        jobs: list[JobPosting],
        owner_id: int,
        query: str = "",
        review_fn: Callable[[JobPosting], JobReview | str] | None = None,
        retrieved_dates: list[str] | None = None,
        notice: str | None = None,
    ):
        super().__init__(timeout=600)
        self.retrieved_dates = retrieved_dates
        self.notice = notice
        self.jobs = jobs
        self.owner_id = owner_id
        self.query = query
        self.review_fn = review_fn
        self.page = 0
        self.message: discord.Message | None = None
        self.render()

    @property
    def page_count(self) -> int:
        return max(1, math.ceil(len(self.jobs) / JOBS_PER_PAGE))

    def page_start(self) -> int:
        return self.page * JOBS_PER_PAGE

    def page_jobs(self) -> list[JobPosting]:
        start = self.page_start()
        return self.jobs[start:start + JOBS_PER_PAGE]

    def render(self) -> None:
        """Rebuild every component for the current page."""
        self.clear_items()
        container = discord.ui.Container(accent_color=ACCENT_COLOR)

        count = len(self.jobs)
        header = "## Employmentinator\n"
        if self.query:
            header += f"Results for **{shorten(self.query, 200)}**\n"
        header += f"-# {count} job{'s' if count != 1 else ''} found"
        if self.notice:
            header += f"\n-# ⚠️ {self.notice}"
        container.add_item(discord.ui.Section(
            discord.ui.TextDisplay(header),
            accessory=discord.ui.Thumbnail(f"attachment://{THUMBNAIL_PATH.name}"),
        ))
        container.add_item(discord.ui.Separator())

        start = self.page_start()
        lines = []
        for offset, job in enumerate(self.page_jobs()):
            line = format_job_line(job, start + offset + 1)
            if self.retrieved_dates is not None:
                stamp = self.retrieved_dates[start + offset]
                line += f" • 🕓 retrieved {stamp[:10]} {stamp[11:16]} UTC"
            lines.append(line)
        container.add_item(discord.ui.TextDisplay("\n".join(lines)))
        container.add_item(discord.ui.Separator())

        prev_button = discord.ui.Button(
            label="< Prev", style=discord.ButtonStyle.primary, disabled=self.page == 0
        )
        prev_button.callback = self.on_prev
        page_label = discord.ui.Button(
            label=f"Page {self.page + 1}/{self.page_count}",
            style=discord.ButtonStyle.secondary,
            disabled=True,
        )
        next_button = discord.ui.Button(
            label="Next >",
            style=discord.ButtonStyle.primary,
            disabled=self.page >= self.page_count - 1,
        )
        next_button.callback = self.on_next
        container.add_item(discord.ui.ActionRow(prev_button, page_label, next_button))

        picker = discord.ui.Select(
            placeholder="Pick a job for an AI review...",
            options=[
                discord.SelectOption(
                    label=shorten(f"{start + offset + 1}. {job.title}", 100),
                    description=shorten(job.company or "Company not listed", 100),
                    value=str(start + offset),
                )
                for offset, job in enumerate(self.page_jobs())
            ],
            disabled=self.review_fn is None,
        )
        picker.callback = self.on_pick
        container.add_item(discord.ui.ActionRow(picker))

        self.add_item(container)

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.owner_id:
            await interaction.response.send_message(
                "This list belongs to someone else. Run /search to get your own.",
                ephemeral=True,
            )
            return False
        return True

    async def on_prev(self, interaction: discord.Interaction) -> None:
        self.page = max(0, self.page - 1)
        self.render()
        await interaction.response.edit_message(view=self)

    async def on_next(self, interaction: discord.Interaction) -> None:
        self.page = min(self.page_count - 1, self.page + 1)
        self.render()
        await interaction.response.edit_message(view=self)

    async def on_pick(self, interaction: discord.Interaction) -> None:
        index = int(interaction.data["values"][0])
        job = self.jobs[index]
        await interaction.response.defer(thinking=True)
        try:
            answer = await to_thread(self.review_fn, job)
            message = format_job_review(answer) if isinstance(answer, JobReview) else answer
        except Exception as error:
            logging.getLogger(__name__).exception("Review from picker failed.")
            message = f"I couldn't complete that review: {error}"
        header = f"**AI review for job {index + 1}: {job.title} — {job.company}**\n"
        for piece in split_message(header + message):
            await interaction.followup.send(piece)

    async def on_timeout(self) -> None:
        for item in self.walk_children():
            if hasattr(item, "disabled"):
                item.disabled = True
        if self.message is not None:
            try:
                await self.message.edit(view=self)
            except discord.HTTPException:
                pass


class SearchHistoryView(discord.ui.View):
    def __init__(
        self,
        history: list[dict],
        owner_id: int,
        history_jobs_getter,
        save_fn,
    ):
        super().__init__(timeout=600)
        self.history = history
        self.owner_id = owner_id
        self.history_jobs_getter = history_jobs_getter
        self.save_fn = save_fn
        self.page = 0
        self.page_size = 25
        self.message = None
        self.history_select = discord.ui.Select (
            placeholder="Select a previous search...",
            min_values=1,
            max_values=1,
            row=0,
        )
        self.history_select.callback = self.select_search
        self.add_item(self.history_select)
        self.update_options()
        self.update_buttons()
    def update_options(self):
        start = self.page * self.page_size
        end = start + self.page_size

        self.history_select.options = []

        for search in self.history[start:end]:
            criteria = search["search_criteria"]
            term = criteria.get("search_term") or "Unknown search"
            location = criteria.get("location") or "Any location"
            timestamp = search["retrieved_at"]

            self.history_select.add_option(
                label=f"{term} - {location}"[:100],
                description=f"Retrieved: {timestamp[:10]} {timestamp[11:16]} UTC",
                value=str(search["search_id"]),
            )
    def update_buttons(self):
        self.previous_page.disabled = self.page == 0
        self.next_page.disabled = (
            (self.page + 1) * self.page_size >= len(self.history)
        )

    @discord.ui.button(
        label="Previous",
        style=discord.ButtonStyle.secondary,
        row=1,
    )
    async def previous_page(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.page -= 1
        self.update_options()
        self.update_buttons()
        await interaction.response.edit_message(view=self)

    @discord.ui.button(
        label="Next",
        style=discord.ButtonStyle.primary,
        row=1,
    )
    async def next_page(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.page += 1
        self.update_options()
        self.update_buttons()
        await interaction.response.edit_message(view=self)
    async def select_search(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)

        try:
            search_id = int(self.history_select.values[0])
        except (ValueError, IndexError, TypeError):
            await interaction.followup.send(
                "Invalid search selection. Please select a saved search.",
                ephemeral=True,
            )
            return

        try:
            jobs = await to_thread(
                self.history_jobs_getter,
                interaction.user.id,
                search_id,
            )
        except Exception:
            logging.getLogger(__name__).exception(
                "Failed to retrieve historical search results."
            )
            await interaction.followup.send(
                "Unable to retrieve this search. Please try again.",
                ephemeral=True,
            )
            return

        if not jobs:
            await interaction.followup.send(
                "No saved jobs found for this search.",
                ephemeral=True,
            )
            return

        if self.save_fn is not None:
            self.save_fn(interaction.user.id, jobs)

        view = JobListView(
            jobs,
            interaction.user.id,
            notice="Saved search results. Listings may no longer be active.",
        )
        view.message = await interaction.followup.send(
            view=view,
            file=thumbnail_file(),
            ephemeral=True,
        )
    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.owner_id:
            await interaction.response.send_message(
                "This search history belongs to someone else.",
                ephemeral=True,
            )
            return False
        return True

    async def on_timeout(self):
        for item in self.children:
            item.disabled = True

        if self.message is not None:
            try:
                await self.message.edit(view=self)
            except discord.HTTPException:
                logging.getLogger(__name__).warning(
                    "Unable to disable expired history controls."
                )
class HistoricalMatchView(discord.ui.View):
    """Offer historical matches or a fresh job search."""

    def __init__(
        self,
        candidates: list[dict],
        owner_id: int,
        save_fn,
        fresh_search_fn,
    ):
        super().__init__(timeout=600)
        self.candidates = candidates
        self.owner_id = owner_id
        self.save_fn = save_fn
        self.fresh_search_fn = fresh_search_fn
        self.message = None
        self.resolved = False

    async def interaction_check(
        self,
        interaction: discord.Interaction,
    ) -> bool:
        if interaction.user.id != self.owner_id:
            await interaction.response.send_message(
                "These search options belong to someone else.",
                ephemeral=True,
            )
            return False

        return True

    async def resolve_choice(
        self,
        interaction: discord.Interaction,
    ) -> bool:
        """Accept only one choice for this search."""

        if self.resolved:
            await interaction.response.send_message(
                "A search option has already been selected.",
                ephemeral=True,
            )
            return False

        self.resolved = True

        for item in self.children:
            item.disabled = True

        await interaction.response.edit_message(view=self)
        self.stop()

        return True

    @discord.ui.button(
        label="View Saved Results",
        style=discord.ButtonStyle.primary,
    )
    async def view_saved_results(
        self,
        interaction: discord.Interaction,
        button: discord.ui.Button,
    ):
        if not await self.resolve_choice(interaction):
            return

        jobs = [
            candidate["job"]
            for candidate in self.candidates
        ]

        retrieved_dates = [
            candidate["retrieved_at"]
            for candidate in self.candidates
        ]

        if self.save_fn is not None:
            self.save_fn(interaction.user.id, jobs)

        view = JobListView(
            jobs,
            interaction.user.id,
            retrieved_dates=retrieved_dates,
            notice=(
                "Saved matching results. These listings were "
                "previously retrieved and may no longer be active."
            ),
        )

        view.message = await interaction.followup.send(
            view=view,
            file=thumbnail_file(),
            ephemeral=True,
            wait=True,
        )

    @discord.ui.button(
        label="Fresh Search",
        style=discord.ButtonStyle.secondary,
    )
    async def fresh_search(
        self,
        interaction: discord.Interaction,
        button: discord.ui.Button,
    ):
        if not await self.resolve_choice(interaction):
            return

        await self.fresh_search_fn(interaction)

    async def on_timeout(self):
        self.resolved = True

        for item in self.children:
            item.disabled = True

        if self.message is not None:
            try:
                await self.message.edit(view=self)
            except discord.HTTPException:
                logging.getLogger(__name__).warning(
                    "Unable to disable expired historical match controls."
                )