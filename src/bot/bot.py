"""Creates and configures the Discord bot."""

import discord
from discord import app_commands
from discord.ext import commands

from .commands import handle_review, handle_search, handle_history,handle_resume_review


def create_bot(parse_fn, search_fn, save_fn, review_fn,save_history_fn=None,history_getter=None,history_jobs_getter=None,historical_candidates_getter=None,history_match_fn=None) -> commands.Bot:
    intents = discord.Intents.default()
    bot = commands.Bot(command_prefix="!", intents=intents)

    @bot.event
    async def on_ready():
        print(f"Logged in as {bot.user}")

    @bot.tree.command(name="search", description="Search for job listings")
    @app_commands.describe(query="Describe the job you are looking for")
    async def search(interaction: discord.Interaction, query: str):
        await handle_search(
            interaction,
            query,
            parse_fn=parse_fn,
            search_fn=search_fn,
            save_fn=save_fn,
            save_history_fn=save_history_fn,
            historical_candidates_getter=historical_candidates_getter,
            history_match_fn=history_match_fn,
            review_fn=review_fn,
        )

    @bot.tree.command(name="review", description="Get an AI review of a job from your last search")
    @app_commands.describe(number="The job number from your last /search list")
    async def review(interaction: discord.Interaction, number: int):
        try:
            await handle_review(interaction, number, review_fn)
        except discord.NotFound as error:
            if error.code == 10062:
                return
            raise

    @bot.tree.command(
        name="resume_review",
        description="Compare your resume with a job from your last search",
    )
    @app_commands.describe(
        number="The job number from your last /search list",
        resume_text="Paste your resume text",
    )
    async def resume_review(
        interaction: discord.Interaction,
        number: int,
        resume_text: str,
    ):
        await handle_resume_review(interaction, number, resume_text)

    @bot.tree.command(
        name="history",
        description="Browse your previous job searches",
    )
    async def history(interaction: discord.Interaction):
        await handle_history(
            interaction,
            history_getter=history_getter,
            history_jobs_getter=history_jobs_getter,
            save_fn=save_fn,
        )
    async def setup_hook():
        synced = await bot.tree.sync()
        print(f"Globally synced {len(synced)} command(s)")
    bot.setup_hook = setup_hook
    return bot
