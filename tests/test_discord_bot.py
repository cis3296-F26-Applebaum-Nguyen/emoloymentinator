import asyncio
from functools import partial
from unittest.mock import AsyncMock, MagicMock

from src.bot.bot import create_bot
from src.core.database import (
    initialize_database,
    save_search,
    get_search_history,
    get_search_jobs,
)
from src.core.models import JobPosting, SearchRequest


def test_search_command():
    interaction = MagicMock()
    interaction.user.id = 1
    interaction.response.send_message = AsyncMock()
    interaction.followup.send = AsyncMock()

    async def fake_search(request):
        return [JobPosting(title=f"{i} {request.search_term}", company="Acme") for i in range(1, 6)]

    bot = create_bot(
        lambda text: SearchRequest(search_term=text),
        fake_search,
        lambda user_id, jobs: None,
        lambda job: "review",
    )
    search = bot.tree.get_command("search")

    asyncio.run(search.callback(interaction, "Python developer"))

    interaction.response.send_message.assert_awaited_once_with("Working on it...")
    kwargs = interaction.followup.send.await_args_list[-1].kwargs
    embed = kwargs["embed"]
    assert embed.title == "Job 1"
    title_field = next(field for field in embed.fields if field.name == "Title")
    assert "Python developer" in title_field.value


def test_search_blank_query_asks_for_input():
    interaction = MagicMock()
    interaction.response.send_message = AsyncMock()
    bot = create_bot(
        lambda text: SearchRequest(search_term=text),
        None,
        lambda user_id, jobs: None,
        lambda job: "review",
    )
    search = bot.tree.get_command("search")

    asyncio.run(search.callback(interaction, "   "))

    interaction.response.send_message.assert_awaited_once_with(
        "Please provide a job search query."
    )

def test_search_saves_history(tmp_path):
    db_path = tmp_path / "history.db"
    initialize_database(db_path)

    interaction = MagicMock()
    interaction.user.id = 12345
    interaction.response.send_message = AsyncMock()
    interaction.followup.send = AsyncMock()

    jobs = [
        JobPosting(title="Python Developer", company="Acme"),
        JobPosting(title="Software Engineer", company="Acme"),
    ]

    async def fake_search(request):
        return jobs

    bot = create_bot(
        lambda text: SearchRequest(search_term=text),
        fake_search,
        lambda user_id, jobs: None,
        lambda job: "review",
        save_history_fn=partial(save_search, db_path),
    )

    search = bot.tree.get_command("search")
    asyncio.run(search.callback(interaction, "Python developer"))

    history = get_search_history(db_path, 12345)

    assert len(history) == 1
    assert history[0]["search_criteria"]["search_term"] == "Python developer"

    search_id = history[0]["search_id"]

    assert get_search_jobs(db_path, 12345, search_id) == jobs
    interaction.followup.send.assert_awaited_once()
def test_history_command_registered():
    bot = create_bot(
        lambda text: SearchRequest(search_term=text),
        None,
        lambda user_id, jobs: None,
        lambda job: "review",
    )

    assert bot.tree.get_command("history") is not None


def test_history_empty(tmp_path):
    db_path = tmp_path / "history.db"
    initialize_database(db_path)

    interaction = MagicMock()
    interaction.user.id = 12345
    interaction.response.defer = AsyncMock()
    interaction.followup.send = AsyncMock()

    bot = create_bot(
        lambda text: SearchRequest(search_term=text),
        None,
        lambda user_id, jobs: None,
        lambda job: "review",
        history_getter=partial(get_search_history, db_path),
        history_jobs_getter=partial(get_search_jobs, db_path),
    )

    history = bot.tree.get_command("history")
    asyncio.run(history.callback(interaction))

    interaction.response.defer.assert_awaited_once_with(
        ephemeral=True
    )

    interaction.followup.send.assert_awaited_once_with(
        "You have no saved searches. Use /search to get started.",
        ephemeral=True,
    )
def test_history_displays_user_searches(tmp_path):
    db_path = tmp_path / "history.db"
    initialize_database(db_path)

    search_id = save_search(
        db_path,
        12345,
        SearchRequest(
            search_term="Python Developer",
            location="Philadelphia",
        ),
        [JobPosting(title="Python Developer", company="Acme")],
    )

    save_search(
        db_path,
        67890,
        SearchRequest(search_term="Data Analyst"),
        [JobPosting(title="Data Analyst", company="Other")],
    )

    interaction = MagicMock()
    interaction.user.id = 12345
    interaction.response.defer = AsyncMock()
    interaction.followup.send = AsyncMock()

    bot = create_bot(
        MagicMock(),
        AsyncMock(),
        MagicMock(),
        MagicMock(),
        history_getter=partial(get_search_history, db_path),
        history_jobs_getter=partial(get_search_jobs, db_path),
    )

    history = bot.tree.get_command("history")
    asyncio.run(history.callback(interaction))

    kwargs = interaction.followup.send.await_args.kwargs
    view = kwargs["view"]

    assert kwargs["ephemeral"] is True
    assert view.owner_id == 12345
    assert len(view.history) == 1

    options = view.history_select.options

    assert len(options) == 1
    assert options[0].value == str(search_id)
    assert "Python Developer" in options[0].label
    assert "Philadelphia" in options[0].label
    assert "Retrieved:" in options[0].description
    assert "UTC" in options[0].description
def test_history_retrieves_saved_jobs(tmp_path):
    db_path = tmp_path / "history.db"
    initialize_database(db_path)

    jobs = [
        JobPosting(
            title="Python Developer",
            company="Acme",
            url="https://example.com/job/1",
        ),
        JobPosting(
            title="Software Engineer",
            company="Acme",
            url="https://example.com/job/2",
        ),
    ]

    search_id = save_search(
        db_path,
        12345,
        SearchRequest(search_term="Python Developer"),
        jobs,
    )

    interaction = MagicMock()
    interaction.user.id = 12345
    interaction.response.defer = AsyncMock()
    interaction.followup.send = AsyncMock()

    parser = MagicMock()
    searcher = AsyncMock()
    saver = MagicMock()
    reviewer = MagicMock()

    bot = create_bot(
        parser,
        searcher,
        saver,
        reviewer,
        history_getter=partial(get_search_history, db_path),
        history_jobs_getter=partial(get_search_jobs, db_path),
    )

    async def recall_search():
        history = bot.tree.get_command("history")
        await history.callback(interaction)

        view = interaction.followup.send.await_args.kwargs["view"]
        view.history_select._values = [str(search_id)]

        await view.history_select.callback(interaction)

    asyncio.run(recall_search())

    kwargs = interaction.followup.send.await_args.kwargs
    view = kwargs["view"]
    embed = kwargs["embed"]

    assert view.jobs == jobs
    assert embed.title == "Job 1"
    assert kwargs["ephemeral"] is True

    link_field = next(
        field for field in embed.fields if field.name == "Link"
    )
    assert jobs[0].url in link_field.value

    saver.assert_called_once_with(12345, jobs)

    parser.assert_not_called()
    searcher.assert_not_called()
    reviewer.assert_not_called()

    assert len(get_search_history(db_path, 12345)) == 1
def test_history_rejects_unauthorized_search(tmp_path):
    db_path = tmp_path / "history.db"
    initialize_database(db_path)

    save_search(
        db_path,
        12345,
        SearchRequest(search_term="Python Developer"),
        [JobPosting(title="Python Developer", company="Acme")],
    )

    other_search_id = save_search(
        db_path,
        67890,
        SearchRequest(search_term="Data Analyst"),
        [JobPosting(title="Data Analyst", company="Other")],
    )

    interaction = MagicMock()
    interaction.user.id = 12345
    interaction.response.defer = AsyncMock()
    interaction.followup.send = AsyncMock()

    saver = MagicMock()

    bot = create_bot(
        MagicMock(),
        AsyncMock(),
        saver,
        MagicMock(),
        history_getter=partial(get_search_history, db_path),
        history_jobs_getter=partial(get_search_jobs, db_path),
    )

    async def attempt_retrieval():
        history = bot.tree.get_command("history")
        await history.callback(interaction)

        view = interaction.followup.send.await_args.kwargs["view"]
        view.history_select._values = [str(other_search_id)]

        await view.history_select.callback(interaction)

    asyncio.run(attempt_retrieval())

    interaction.followup.send.assert_awaited_with(
        "No saved jobs found for this search.",
        ephemeral=True,
    )

    saver.assert_not_called()
def test_history_rejects_malformed_selection(tmp_path):
    db_path = tmp_path / "history.db"
    initialize_database(db_path)

    save_search(
        db_path,
        12345,
        SearchRequest(search_term="Python Developer"),
        [JobPosting(title="Python Developer", company="Acme")],
    )

    interaction = MagicMock()
    interaction.user.id = 12345
    interaction.response.defer = AsyncMock()
    interaction.followup.send = AsyncMock()

    saver = MagicMock()
    jobs_getter = MagicMock()

    bot = create_bot(
        MagicMock(),
        AsyncMock(),
        saver,
        MagicMock(),
        history_getter=partial(get_search_history, db_path),
        history_jobs_getter=jobs_getter,
    )

    async def attempt_retrieval():
        history = bot.tree.get_command("history")
        await history.callback(interaction)

        view = interaction.followup.send.await_args.kwargs["view"]

        for values in (["invalid"], []):
            view.history_select._values = values
            await view.history_select.callback(interaction)

            interaction.followup.send.assert_awaited_with(
                "Invalid search selection. Please select a saved search.",
                ephemeral=True,
            )

    asyncio.run(attempt_retrieval())

    saver.assert_not_called()
    jobs_getter.assert_not_called()
def test_history_pagination(tmp_path):
    db_path = tmp_path / "history.db"
    initialize_database(db_path)

    for i in range(26):
        save_search(
            db_path,
            12345,
            SearchRequest(search_term=f"Search {i}"),
            [JobPosting(title=f"Job {i}", company="Acme")],
            history_limit=26,
        )

    interaction = MagicMock()
    interaction.user.id = 12345
    interaction.response.defer = AsyncMock()
    interaction.response.edit_message = AsyncMock()
    interaction.followup.send = AsyncMock()

    bot = create_bot(
        MagicMock(),
        AsyncMock(),
        MagicMock(),
        MagicMock(),
        history_getter=partial(get_search_history, db_path),
        history_jobs_getter=partial(get_search_jobs, db_path),
    )

    async def check_pagination():
        history = bot.tree.get_command("history")
        await history.callback(interaction)

        view = interaction.followup.send.await_args.kwargs["view"]

        assert len(view.history_select.options) == 25
        assert view.previous_page.disabled is True
        assert view.next_page.disabled is False

        await view.next_page.callback(interaction)

        assert view.page == 1
        assert len(view.history_select.options) == 1
        assert view.previous_page.disabled is False
        assert view.next_page.disabled is True

        await view.previous_page.callback(interaction)

        assert view.page == 0
        assert len(view.history_select.options) == 25
        assert view.previous_page.disabled is True
        assert view.next_page.disabled is False

    asyncio.run(check_pagination())


def test_history_view_owner_restriction():
    from src.bot.views import SearchHistoryView

    async def check_owner():
        view = SearchHistoryView(
            [
                {
                    "search_id": 1,
                    "search_criteria": {
                        "search_term": "Python Developer"
                    },
                    "retrieved_at": "2026-12-01T12:00:00+00:00",
                }
            ],
            12345,
            MagicMock(),
            MagicMock(),
        )

        owner = MagicMock()
        owner.user.id = 12345

        stranger = MagicMock()
        stranger.user.id = 67890
        stranger.response.send_message = AsyncMock()

        assert await view.interaction_check(owner) is True
        assert await view.interaction_check(stranger) is False

        stranger.response.send_message.assert_awaited_once_with(
            "This search history belongs to someone else.",
            ephemeral=True,
        )

    asyncio.run(check_owner())


def test_history_view_timeout():
    from src.bot.views import SearchHistoryView

    async def check_timeout():
        view = SearchHistoryView(
            [
                {
                    "search_id": 1,
                    "search_criteria": {
                        "search_term": "Python Developer"
                    },
                    "retrieved_at": "2026-12-01T12:00:00+00:00",
                }
            ],
            12345,
            MagicMock(),
            MagicMock(),
        )

        view.message = MagicMock()
        view.message.edit = AsyncMock()

        await view.on_timeout()

        assert all(item.disabled for item in view.children)
        view.message.edit.assert_awaited_once_with(view=view)

    asyncio.run(check_timeout())


def test_history_database_failure():
    interaction = MagicMock()
    interaction.user.id = 12345
    interaction.response.defer = AsyncMock()
    interaction.followup.send = AsyncMock()

    getter = MagicMock(
        side_effect=RuntimeError("Database unavailable")
    )

    bot = create_bot(
        MagicMock(),
        AsyncMock(),
        MagicMock(),
        MagicMock(),
        history_getter=getter,
        history_jobs_getter=MagicMock(),
    )

    history = bot.tree.get_command("history")
    asyncio.run(history.callback(interaction))

    interaction.followup.send.assert_awaited_once_with(
        "Unable to retrieve your search history. Please try again.",
        ephemeral=True,
    )


def test_history_unavailable():
    interaction = MagicMock()
    interaction.user.id = 12345
    interaction.response.defer = AsyncMock()
    interaction.followup.send = AsyncMock()

    bot = create_bot(
        MagicMock(),
        AsyncMock(),
        MagicMock(),
        MagicMock(),
    )

    history = bot.tree.get_command("history")
    asyncio.run(history.callback(interaction))

    interaction.followup.send.assert_awaited_once_with(
        "Search history is currently unavailable.",
        ephemeral=True,
    )


def test_history_job_retrieval_failure():
    from src.bot.views import SearchHistoryView

    interaction = MagicMock()
    interaction.user.id = 12345
    interaction.response.defer = AsyncMock()
    interaction.followup.send = AsyncMock()

    saver = MagicMock()
    getter = MagicMock(
        side_effect=RuntimeError("Database unavailable")
    )

    async def check_failure():
        view = SearchHistoryView(
            [
                {
                    "search_id": 1,
                    "search_criteria": {
                        "search_term": "Python Developer"
                    },
                    "retrieved_at": "2026-12-01T12:00:00+00:00",
                }
            ],
            12345,
            getter,
            saver,
        )

        view.history_select._values = ["1"]
        await view.history_select.callback(interaction)

    asyncio.run(check_failure())

    interaction.followup.send.assert_awaited_once_with(
        "Unable to retrieve this search. Please try again.",
        ephemeral=True,
    )

    saver.assert_not_called()