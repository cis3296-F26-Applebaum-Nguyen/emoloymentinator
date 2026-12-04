import asyncio
from functools import partial
from unittest.mock import AsyncMock, MagicMock

from src.bot.bot import create_bot
from src.core.database import (
    initialize_database,
    save_search,
    get_search_history,
    get_search_jobs,
    get_historical_candidates,
)
from src.core.history_matcher import match_historical_jobs
from src.bot.views import HistoricalMatchView, JobListView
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
def make_matching_interaction(user_id=12345):
    interaction = MagicMock()
    interaction.user.id = user_id
    interaction.response.send_message = AsyncMock()
    interaction.response.edit_message = AsyncMock()
    interaction.response.defer = AsyncMock()
    interaction.followup.send = AsyncMock()
    return interaction


def make_matching_test_setup(db_path, with_history=True):
    initialize_database(db_path)

    saved_jobs = [
        JobPosting(
            title="Python Developer",
            company="Acme",
            url="https://example.com/saved/1",
        ),
        JobPosting(
            title="Backend Python Developer",
            company="Acme",
            url="https://example.com/saved/2",
        ),
    ]

    fresh_jobs = [
        JobPosting(
            title="Python Engineer",
            company="New Company",
            url="https://example.com/fresh/1",
        ),
    ]

    if with_history:
        save_search(
            db_path,
            12345,
            SearchRequest(search_term="Python Developer"),
            saved_jobs,
        )

    candidates = get_historical_candidates(db_path, 12345)

    ai = MagicMock(
        return_value=(
            '{"matching_job_ids": ['
            + ", ".join(
                str(candidate["job_id"])
                for candidate in candidates
            )
            + "]}"
        )
    )

    parser = MagicMock(
        side_effect=lambda text: SearchRequest(search_term=text)
    )

    searcher = AsyncMock(return_value=fresh_jobs)
    saver = MagicMock()
    history_saver = MagicMock(
        wraps=partial(save_search, db_path)
    )

    getter = MagicMock(
        wraps=partial(get_historical_candidates, db_path)
    )

    matcher = MagicMock(
        wraps=partial(match_historical_jobs, ai_fn=ai)
    )

    bot = create_bot(
        parser,
        searcher,
        saver,
        MagicMock(),
        save_history_fn=history_saver,
        historical_candidates_getter=getter,
        history_match_fn=matcher,
    )

    return {
        "bot": bot,
        "ai": ai,
        "parser": parser,
        "searcher": searcher,
        "saver": saver,
        "history_saver": history_saver,
        "getter": getter,
        "matcher": matcher,
        "candidates": candidates,
        "fresh_jobs": fresh_jobs,
    }


async def run_matching_search(setup, interaction):
    search = setup["bot"].tree.get_command("search")
    await search.callback(interaction, "Python Developer")


def assert_fresh_search_completed(setup):
    setup["parser"].assert_called_once_with("Python Developer")

    setup["searcher"].assert_awaited_once_with(
        SearchRequest(search_term="Python Developer")
    )

    setup["saver"].assert_called_once_with(
        12345,
        setup["fresh_jobs"],
    )

    setup["history_saver"].assert_called_once_with(
        12345,
        SearchRequest(search_term="Python Developer"),
        setup["fresh_jobs"],
    )
def test_matching_blank_query_skips_all_operations(tmp_path):
    setup = make_matching_test_setup(tmp_path / "history.db")
    interaction = make_matching_interaction()

    search = setup["bot"].tree.get_command("search")
    asyncio.run(search.callback(interaction, "   "))

    interaction.response.send_message.assert_awaited_once_with(
        "Please provide a job search query."
    )

    setup["getter"].assert_not_called()
    setup["matcher"].assert_not_called()
    setup["ai"].assert_not_called()
    setup["parser"].assert_not_called()
    setup["searcher"].assert_not_called()
    setup["saver"].assert_not_called()
    setup["history_saver"].assert_not_called()


def test_matching_empty_history_skips_ai_matching(tmp_path):
    db_path = tmp_path / "history.db"
    setup = make_matching_test_setup(
        db_path,
        with_history=False,
    )
    interaction = make_matching_interaction()

    asyncio.run(run_matching_search(setup, interaction))

    setup["getter"].assert_called_once_with(12345)
    setup["matcher"].assert_not_called()
    setup["ai"].assert_not_called()

    assert_fresh_search_completed(setup)

    assert len(get_search_history(db_path, 12345)) == 1

    view = interaction.followup.send.await_args.kwargs["view"]
    assert isinstance(view, JobListView)


def test_matching_results_present_private_choice(tmp_path):
    setup = make_matching_test_setup(tmp_path / "history.db")
    interaction = make_matching_interaction()

    asyncio.run(run_matching_search(setup, interaction))

    call = interaction.followup.send.await_args
    view = call.kwargs["view"]

    assert isinstance(view, HistoricalMatchView)
    assert view.owner_id == 12345
    assert len(view.candidates) == 2
    assert call.kwargs["ephemeral"] is True
    assert call.kwargs["wait"] is True
    assert "2 potentially relevant" in call.args[0]
    assert "may no longer be active" in call.args[0]

    assert view.view_saved_results.label == "View Saved Results"
    assert view.fresh_search.label == "Fresh Search"

    setup["getter"].assert_called_once_with(12345)
    setup["matcher"].assert_called_once_with(
        "Python Developer",
        setup["candidates"],
    )
    setup["ai"].assert_called_once()

    setup["parser"].assert_not_called()
    setup["searcher"].assert_not_called()
    setup["saver"].assert_not_called()
    setup["history_saver"].assert_not_called()


def test_matching_view_saved_results(tmp_path):
    db_path = tmp_path / "history.db"
    setup = make_matching_test_setup(db_path)
    interaction = make_matching_interaction()
    button_interaction = make_matching_interaction()

    original_history = get_search_history(db_path, 12345)
    original_candidates = get_historical_candidates(
        db_path,
        12345,
    )

    async def select_saved():
        await run_matching_search(setup, interaction)

        choice_view = (
            interaction.followup.send.await_args.kwargs["view"]
        )

        assert await choice_view.interaction_check(
            button_interaction
        ) is True

        await choice_view.view_saved_results.callback(
            button_interaction
        )

        assert choice_view.resolved is True
        assert all(
            item.disabled for item in choice_view.children
        )

    asyncio.run(select_saved())

    call = button_interaction.followup.send.await_args
    view = call.kwargs["view"]
    embed = call.kwargs["embed"]

    expected_jobs = [
        candidate["job"]
        for candidate in setup["candidates"]
    ]

    assert isinstance(view, JobListView)
    assert view.jobs == expected_jobs
    assert call.kwargs["ephemeral"] is True
    assert "may no longer be active" in call.kwargs["content"]

    retrieved_field = next(
        field for field in embed.fields
        if field.name == "Previously Retrieved"
    )

    timestamp = setup["candidates"][0]["retrieved_at"]

    assert retrieved_field.value == (
        f"{timestamp[:10]} {timestamp[11:16]} UTC"
    )

    setup["saver"].assert_called_once_with(
        12345,
        expected_jobs,
    )

    setup["ai"].assert_called_once()
    setup["parser"].assert_not_called()
    setup["searcher"].assert_not_called()
    setup["history_saver"].assert_not_called()

    assert get_search_history(
        db_path,
        12345,
    ) == original_history

    assert get_historical_candidates(
        db_path,
        12345,
    ) == original_candidates
def test_matching_fresh_search_selection(tmp_path):
    db_path = tmp_path / "history.db"
    setup = make_matching_test_setup(db_path)
    interaction = make_matching_interaction()
    button_interaction = make_matching_interaction()

    async def select_fresh():
        await run_matching_search(setup, interaction)

        view = (
            interaction.followup.send.await_args.kwargs["view"]
        )

        await view.fresh_search.callback(button_interaction)

        assert view.resolved is True
        assert all(item.disabled for item in view.children)

    asyncio.run(select_fresh())

    setup["getter"].assert_called_once_with(12345)
    setup["matcher"].assert_called_once()
    setup["ai"].assert_called_once()

    assert_fresh_search_completed(setup)

    assert len(get_search_history(db_path, 12345)) == 2

    view = (
        button_interaction.followup.send.await_args.kwargs["view"]
    )

    assert isinstance(view, JobListView)
    assert view.jobs == setup["fresh_jobs"]
    assert view.retrieved_dates is None


def test_matching_no_matches_falls_back(tmp_path):
    setup = make_matching_test_setup(tmp_path / "history.db")
    interaction = make_matching_interaction()

    setup["ai"].return_value = '{"matching_job_ids": []}'

    asyncio.run(run_matching_search(setup, interaction))

    setup["matcher"].assert_called_once()
    setup["ai"].assert_called_once()

    assert_fresh_search_completed(setup)

    view = interaction.followup.send.await_args.kwargs["view"]
    assert isinstance(view, JobListView)


def test_matching_ai_failure_falls_back(tmp_path):
    setup = make_matching_test_setup(tmp_path / "history.db")
    interaction = make_matching_interaction()

    setup["ai"].side_effect = RuntimeError("AI unavailable")

    asyncio.run(run_matching_search(setup, interaction))

    setup["matcher"].assert_called_once()
    setup["ai"].assert_called_once()

    assert_fresh_search_completed(setup)

    view = interaction.followup.send.await_args.kwargs["view"]
    assert isinstance(view, JobListView)


def test_matching_invalid_ai_response_falls_back(tmp_path):
    setup = make_matching_test_setup(tmp_path / "history.db")
    interaction = make_matching_interaction()

    setup["ai"].return_value = (
        '{"matching_job_ids": [999999]}'
    )

    asyncio.run(run_matching_search(setup, interaction))

    setup["matcher"].assert_called_once()
    setup["ai"].assert_called_once()

    assert_fresh_search_completed(setup)

    view = interaction.followup.send.await_args.kwargs["view"]
    assert isinstance(view, JobListView)


def test_matching_database_failure_falls_back(tmp_path):
    setup = make_matching_test_setup(tmp_path / "history.db")
    interaction = make_matching_interaction()

    setup["getter"].side_effect = RuntimeError(
        "Database unavailable"
    )

    asyncio.run(run_matching_search(setup, interaction))

    setup["getter"].assert_called_once_with(12345)
    setup["matcher"].assert_not_called()
    setup["ai"].assert_not_called()

    assert_fresh_search_completed(setup)

    view = interaction.followup.send.await_args.kwargs["view"]
    assert isinstance(view, JobListView)
def test_matching_repeated_selection_prevented(tmp_path):
    setup = make_matching_test_setup(tmp_path / "history.db")
    interaction = make_matching_interaction()

    first_click = make_matching_interaction()
    second_click = make_matching_interaction()
    third_click = make_matching_interaction()

    async def repeat_selection():
        await run_matching_search(setup, interaction)

        view = (
            interaction.followup.send.await_args.kwargs["view"]
        )

        await asyncio.gather(
            view.fresh_search.callback(first_click),
            view.fresh_search.callback(second_click),
        )

        await view.view_saved_results.callback(third_click)

        assert view.resolved is True
        assert all(item.disabled for item in view.children)

    asyncio.run(repeat_selection())

    setup["ai"].assert_called_once()

    assert_fresh_search_completed(setup)

    assert (
        first_click.response.send_message.await_count
        + second_click.response.send_message.await_count
    ) == 1

    third_click.response.send_message.assert_awaited_once_with(
        "A search option has already been selected.",
        ephemeral=True,
    )


def test_matching_view_owner_restriction(tmp_path):
    setup = make_matching_test_setup(tmp_path / "history.db")
    interaction = make_matching_interaction()
    stranger = make_matching_interaction(user_id=67890)

    async def check_owner():
        await run_matching_search(setup, interaction)

        view = (
            interaction.followup.send.await_args.kwargs["view"]
        )

        assert await view.interaction_check(interaction) is True
        assert await view.interaction_check(stranger) is False
        assert view.resolved is False

    asyncio.run(check_owner())

    stranger.response.send_message.assert_awaited_once_with(
        "These search options belong to someone else.",
        ephemeral=True,
    )

    setup["parser"].assert_not_called()
    setup["searcher"].assert_not_called()
    setup["saver"].assert_not_called()
    setup["history_saver"].assert_not_called()


def test_matching_retrieval_dates_follow_navigation():
    jobs = [
        JobPosting(title="Python Developer", company="Acme"),
        JobPosting(title="Backend Developer", company="Acme"),
    ]

    dates = [
        "2026-12-03T14:30:00+00:00",
        "2026-12-01T10:15:00+00:00",
    ]

    interaction = make_matching_interaction()

    def get_retrieved_date(embed):
        return next(
            field.value for field in embed.fields
            if field.name == "Previously Retrieved"
        )

    async def check_navigation():
        view = JobListView(
            jobs,
            12345,
            retrieved_dates=dates,
        )

        assert get_retrieved_date(view.build_embed()) == (
            "2026-12-03 14:30 UTC"
        )

        assert view.previous_button.disabled is True
        assert view.next_button.disabled is False

        await view.next_button.callback(interaction)

        assert get_retrieved_date(view.build_embed()) == (
            "2026-12-01 10:15 UTC"
        )

        assert view.previous_button.disabled is False
        assert view.next_button.disabled is True

        await view.previous_button.callback(interaction)

        assert get_retrieved_date(view.build_embed()) == (
            "2026-12-03 14:30 UTC"
        )

        fresh_view = JobListView(jobs, 12345)

        assert not any(
            field.name == "Previously Retrieved"
            for field in fresh_view.build_embed().fields
        )

    asyncio.run(check_navigation())


def test_matching_view_timeout(tmp_path):
    setup = make_matching_test_setup(tmp_path / "history.db")
    interaction = make_matching_interaction()
    late_click = make_matching_interaction()

    async def check_timeout():
        await run_matching_search(setup, interaction)

        view = (
            interaction.followup.send.await_args.kwargs["view"]
        )

        view.message = MagicMock()
        view.message.edit = AsyncMock()

        await view.on_timeout()

        assert view.resolved is True
        assert all(item.disabled for item in view.children)

        view.message.edit.assert_awaited_once_with(view=view)

        await view.fresh_search.callback(late_click)

    asyncio.run(check_timeout())

    late_click.response.send_message.assert_awaited_once_with(
        "A search option has already been selected.",
        ephemeral=True,
    )

    setup["ai"].assert_called_once()
    setup["parser"].assert_not_called()
    setup["searcher"].assert_not_called()
    setup["saver"].assert_not_called()
    setup["history_saver"].assert_not_called()


def test_matching_candidates_are_user_isolated(tmp_path):
    db_path = tmp_path / "history.db"
    setup = make_matching_test_setup(db_path)
    interaction = make_matching_interaction()

    save_search(
        db_path,
        67890,
        SearchRequest(search_term="Python Developer"),
        [
            JobPosting(
                title="Python Developer",
                company="Other User Company",
                url="https://example.com/other-user",
            ),
        ],
    )

    asyncio.run(run_matching_search(setup, interaction))

    setup["getter"].assert_called_once_with(12345)

    setup["matcher"].assert_called_once_with(
        "Python Developer",
        setup["candidates"],
    )

    setup["ai"].assert_called_once()

    prompt = setup["ai"].call_args.args[0]

    assert "Other User Company" not in prompt

    view = interaction.followup.send.await_args.kwargs["view"]

    assert isinstance(view, HistoricalMatchView)
    assert len(view.candidates) == 2

    assert all(
        candidate["job"].company == "Acme"
        for candidate in view.candidates
    )

    setup["parser"].assert_not_called()
    setup["searcher"].assert_not_called()