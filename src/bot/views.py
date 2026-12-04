import logging
from asyncio import to_thread
import discord

from ..core.models import JobPosting
from .formatting import build_job_embed


class JobListView(discord.ui.View):
    def __init__(
        self,
        jobs: list[JobPosting],
        owner_id: int,
        retrieved_dates: list[str] | None = None,
    ):
        super().__init__(timeout=600)
        self.jobs = jobs
        self.owner_id = owner_id
        self.retrieved_dates = retrieved_dates
        self.index = 0
        self.message: discord.Message | None = None
        self.update_buttons()

    def build_embed(self) -> discord.Embed:
        embed = build_job_embed(
            self.jobs[self.index],
            self.index + 1,
            len(self.jobs),
        )

        if self.retrieved_dates is not None:
            timestamp = self.retrieved_dates[self.index]

            embed.add_field(
                name="Previously Retrieved",
                value=f"{timestamp[:10]} {timestamp[11:16]} UTC",
                inline=False,
            )

        return embed

    def update_buttons(self):
        # Grey out Previous on the first job and Next on the last
        self.previous_button.disabled = self.index == 0
        self.next_button.disabled = self.index == len(self.jobs) - 1

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        # Runs before every click. Only the person who ran /search can flip pages,
        # because /review reads THEIR saved list.
        if interaction.user.id != self.owner_id:
            await interaction.response.send_message(
                "This list belongs to someone else. Run /search to get your own.",
                ephemeral=True,  # only the clicker sees this message
            )
            return False
        return True

    @discord.ui.button(label="Previous", style=discord.ButtonStyle.secondary)
    async def previous_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.index -= 1
        self.update_buttons()
        # Edit the existing message instead of posting a new one
        await interaction.response.edit_message(embed=self.build_embed(), view=self)

    @discord.ui.button(label="Next", style=discord.ButtonStyle.primary)
    async def next_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.index += 1
        self.update_buttons()
        await interaction.response.edit_message(embed=self.build_embed(), view=self)

    async def on_timeout(self):
        # Grey out both buttons so they don't show a confusing "interaction failed"
        for button in self.children:
            if isinstance(button, discord.ui.Button):
                button.disabled = True
        if self.message is not None:
            await self.message.edit(view=self)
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

        view = JobListView(jobs, interaction.user.id)
        view.message = await interaction.followup.send(
            content="Saved search results. Listings may no longer be active.",
            embed=view.build_embed(),
            view=view,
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
        )

        view.message = await interaction.followup.send(
            content=(
                "Saved matching results. These listings were "
                "previously retrieved and may no longer be active."
            ),
            embed=view.build_embed(),
            view=view,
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