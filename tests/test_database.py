import sqlite3
import pytest

from src.core import database
from src.core.database import (
    SEARCH_HISTORY_LIMIT,
    initialize_database,
    save_search,
    get_search_history,
    get_search_jobs,
    get_historical_candidates,
)
from src.core.models import JobPosting, SearchRequest


def test_initialize_database(tmp_path):
    db_path = tmp_path / "history.db"

    initialize_database(db_path)

    assert db_path.exists()

    with sqlite3.connect(db_path) as connection:
        tables = connection.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table'"
        ).fetchall()

    table_names = {row[0] for row in tables}

    assert "searches" in table_names
    assert "jobs" in table_names
    assert "search_results" in table_names

def test_save_and_retrieve_search(tmp_path):
    db_path = tmp_path / "history.db"
    initialize_database(db_path)

    request = SearchRequest(search_term="Python developer")

    jobs = [
        JobPosting(title="Python Developer", company="Acme"),
        JobPosting(title="Software Engineer", company="Acme"),
    ]

    search_id = save_search(db_path, 12345, request, jobs)

    history = get_search_history(db_path, 12345)

    assert len(history) == 1
    assert history[0]["search_id"] == search_id
    assert history[0]["search_criteria"]["search_term"] == "Python developer"
    assert history[0]["retrieved_at"]

    retrieved_jobs = get_search_jobs(db_path, 12345, search_id)

    assert retrieved_jobs == jobs

def test_job_deduplication(tmp_path):
    db_path = tmp_path / "history.db"
    initialize_database(db_path)

    shared_job = JobPosting(
        title="Python Developer",
        company="Acme",
    )

    first_jobs = [
        shared_job,
        JobPosting(title="Software Engineer", company="Acme"),
    ]

    second_jobs = [
        shared_job,
        JobPosting(title="Backend Developer", company="Acme"),
    ]

    first_id = save_search(
        db_path, 12345,
        SearchRequest(search_term="Python developer"),
        first_jobs,
    )

    second_id = save_search(
        db_path, 12345,
        SearchRequest(search_term="Backend developer"),
        second_jobs,
    )

    with sqlite3.connect(db_path) as connection:
        for table, expected in [
            ("searches", 2),
            ("jobs", 3),
            ("search_results", 4),
        ]:
            count = connection.execute(
                f"SELECT COUNT(*) FROM {table}"
            ).fetchone()[0]

            assert count == expected

    assert get_search_jobs(db_path, 12345, first_id) == first_jobs
    assert get_search_jobs(db_path, 12345, second_id) == second_jobs

def test_user_search_isolation(tmp_path):
    db_path = tmp_path / "history.db"
    initialize_database(db_path)

    first_jobs = [
        JobPosting(title="Python Developer", company="Acme")
    ]

    second_jobs = [
        JobPosting(title="Data Analyst", company="Acme")
    ]

    first_id = save_search(
        db_path, 12345,
        SearchRequest(search_term="Python developer"),
        first_jobs,
    )

    second_id = save_search(
        db_path, 67890,
        SearchRequest(search_term="Data analyst"),
        second_jobs,
    )

    first_history = get_search_history(db_path, 12345)
    second_history = get_search_history(db_path, 67890)

    assert len(first_history) == 1
    assert len(second_history) == 1

    assert first_history[0]["search_id"] == first_id
    assert second_history[0]["search_id"] == second_id

    # Verify legitimate access
    assert get_search_jobs(db_path, 12345, first_id) == first_jobs
    assert get_search_jobs(db_path, 67890, second_id) == second_jobs

    # Verify unauthorized access returns nothing
    assert get_search_jobs(db_path, 12345, second_id) == []
    assert get_search_jobs(db_path, 67890, first_id) == []

def test_missing_search_history(tmp_path):
    db_path = tmp_path / "history.db"
    initialize_database(db_path)

    assert get_search_history(db_path, 12345) == []
    assert get_search_jobs(db_path, 12345, 999) == []

def test_updated_job_preserves_history(tmp_path):
    db_path = tmp_path / "history.db"
    initialize_database(db_path)

    request = SearchRequest(search_term="Python developer")

    original_job = JobPosting(
        title="Python Developer",
        company="Acme",
        url="https://example.com/job/1",
        description="Requires one year of experience.",
    )

    updated_job = JobPosting(
        title="Python Developer",
        company="Acme",
        url="https://example.com/job/1",
        description="Requires three years of experience.",
    )

    first_id = save_search(
        db_path, 12345, request, [original_job]
    )

    second_id = save_search(
        db_path, 12345, request, [updated_job]
    )

    assert get_search_jobs(db_path, 12345, first_id) == [original_job]
    assert get_search_jobs(db_path, 12345, second_id) == [updated_job]

    with sqlite3.connect(db_path) as connection:
        count = connection.execute(
            "SELECT COUNT(*) FROM jobs"
        ).fetchone()[0]

        assert count == 2

    history = get_search_history(db_path, 12345)

    assert [s["search_id"] for s in history] == [second_id, first_id]

def test_default_search_history_retention(tmp_path):
    db_path = tmp_path / "history.db"
    initialize_database(db_path)

    search_ids = []

    for number in range(SEARCH_HISTORY_LIMIT + 2):
        search_id = save_search(
            db_path,
            12345,
            SearchRequest(search_term=f"Search {number}"),
            [JobPosting(title=f"Job {number}", company="Acme")],
        )

        search_ids.append(search_id)

    history = get_search_history(db_path, 12345)

    assert len(history) == SEARCH_HISTORY_LIMIT

    assert [s["search_id"] for s in history] == list(
        reversed(search_ids[-SEARCH_HISTORY_LIMIT:])
    )

    for search_id in search_ids[:-SEARCH_HISTORY_LIMIT]:
        assert get_search_jobs(db_path, 12345, search_id) == []


def test_custom_search_history_retention(tmp_path):
    db_path = tmp_path / "history.db"
    initialize_database(db_path)

    search_ids = []

    for number in range(5):
        search_id = save_search(
            db_path,
            12345,
            SearchRequest(search_term=f"Search {number}"),
            [JobPosting(title=f"Job {number}", company="Acme")],
            history_limit=3,
        )

        search_ids.append(search_id)

    history = get_search_history(db_path, 12345)

    assert len(history) == 3
    assert [s["search_id"] for s in history] == list(
        reversed(search_ids[-3:])
    )


def test_retention_preserves_other_users_history(tmp_path):
    db_path = tmp_path / "history.db"
    initialize_database(db_path)

    other_jobs = [
        JobPosting(title="Data Analyst", company="Acme")
    ]

    other_search_id = save_search(
        db_path,
        67890,
        SearchRequest(search_term="Data analyst"),
        other_jobs,
    )

    for number in range(SEARCH_HISTORY_LIMIT + 2):
        save_search(
            db_path,
            12345,
            SearchRequest(search_term=f"Search {number}"),
            [JobPosting(title=f"Job {number}", company="Acme")],
        )

    first_history = get_search_history(db_path, 12345)
    other_history = get_search_history(db_path, 67890)

    assert len(first_history) == SEARCH_HISTORY_LIMIT
    assert len(other_history) == 1
    assert other_history[0]["search_id"] == other_search_id

    assert get_search_jobs(
        db_path, 67890, other_search_id
    ) == other_jobs


def test_retention_removes_orphaned_jobs(tmp_path):
    db_path = tmp_path / "history.db"
    initialize_database(db_path)

    old_search_id = save_search(
        db_path,
        12345,
        SearchRequest(search_term="Old search"),
        [JobPosting(title="Old Job", company="Acme")],
        history_limit=1,
    )

    new_search_id = save_search(
        db_path,
        12345,
        SearchRequest(search_term="New search"),
        [JobPosting(title="New Job", company="Acme")],
        history_limit=1,
    )

    with sqlite3.connect(db_path) as connection:
        remaining_jobs = connection.execute(
            "SELECT title FROM jobs"
        ).fetchall()

        remaining_relationships = connection.execute(
            "SELECT search_id FROM search_results"
        ).fetchall()

    assert remaining_jobs == [("New Job",)]
    assert remaining_relationships == [(new_search_id,)]
    assert get_search_jobs(db_path, 12345, old_search_id) == []


def test_retention_preserves_shared_jobs(tmp_path):
    db_path = tmp_path / "history.db"
    initialize_database(db_path)

    shared_job = JobPosting(
        title="Python Developer",
        company="Acme",
    )

    old_search_id = save_search(
        db_path,
        12345,
        SearchRequest(search_term="Python developer"),
        [shared_job],
        history_limit=1,
    )

    other_search_id = save_search(
        db_path,
        67890,
        SearchRequest(search_term="Python developer"),
        [shared_job],
    )

    new_job = JobPosting(
        title="Data Analyst",
        company="Acme",
    )

    new_search_id = save_search(
        db_path,
        12345,
        SearchRequest(search_term="Data analyst"),
        [new_job],
        history_limit=1,
    )

    assert get_search_jobs(db_path, 12345, old_search_id) == []

    assert get_search_jobs(
        db_path, 67890, other_search_id
    ) == [shared_job]

    assert get_search_jobs(
        db_path, 12345, new_search_id
    ) == [new_job]

    with sqlite3.connect(db_path) as connection:
        count = connection.execute(
            "SELECT COUNT(*) FROM jobs"
        ).fetchone()[0]

    assert count == 2


def test_retention_cleanup_failure_rolls_back(tmp_path, monkeypatch):
    db_path = tmp_path / "history.db"
    initialize_database(db_path)

    original_job = JobPosting(
        title="Original Job",
        company="Acme",
    )

    original_id = save_search(
        db_path,
        12345,
        SearchRequest(search_term="Original search"),
        [original_job],
        history_limit=1,
    )

    original_cleanup = database._delete_orphaned_jobs

    def failing_cleanup(connection):
        original_cleanup(connection)
        raise RuntimeError("Simulated cleanup failure")

    monkeypatch.setattr(
        database,
        "_delete_orphaned_jobs",
        failing_cleanup,
    )

    with pytest.raises(RuntimeError, match="Simulated cleanup failure"):
        save_search(
            db_path,
            12345,
            SearchRequest(search_term="New search"),
            [JobPosting(title="New Job", company="Acme")],
            history_limit=1,
        )

    history = get_search_history(db_path, 12345)

    assert len(history) == 1
    assert history[0]["search_id"] == original_id

    assert get_search_jobs(
        db_path, 12345, original_id
    ) == [original_job]

    with sqlite3.connect(db_path) as connection:
        for table in ("searches", "jobs", "search_results"):
            count = connection.execute(
                f"SELECT COUNT(*) FROM {table}"
            ).fetchone()[0]

            assert count == 1


def test_invalid_search_history_limit(tmp_path):
    db_path = tmp_path / "history.db"
    initialize_database(db_path)

    for invalid_limit in (0, -1):
        with pytest.raises(ValueError, match="at least 1"):
            save_search(
                db_path,
                12345,
                SearchRequest(search_term="Python developer"),
                [JobPosting(title="Python Developer", company="Acme")],
                history_limit=invalid_limit,
            )

    assert get_search_history(db_path, 12345) == []

    with sqlite3.connect(db_path) as connection:
        for table in ("searches", "jobs", "search_results"):
            count = connection.execute(
                f"SELECT COUNT(*) FROM {table}"
            ).fetchone()[0]

            assert count == 0
def test_remote_status_persistence(tmp_path):
    db_path = tmp_path / "history.db"
    initialize_database(db_path)

    jobs = [
        JobPosting(
            title="Remote Developer",
            company="Acme",
            is_remote=True,
        ),
        JobPosting(
            title="Onsite Developer",
            company="Acme",
            is_remote=False,
        ),
        JobPosting(
            title="Developer",
            company="Acme",
            is_remote=None,
        ),
    ]

    search_id = save_search(
        db_path,
        12345,
        SearchRequest(search_term="Developer"),
        jobs,
    )

    retrieved = get_search_jobs(
        db_path, 12345, search_id
    )

    assert retrieved == jobs
    assert retrieved[0].is_remote is True
    assert retrieved[1].is_remote is False
    assert retrieved[2].is_remote is None
def test_legacy_database_migration(tmp_path):
    db_path = tmp_path / "legacy.db"

    legacy_schema = database.SCHEMA.replace(
        "date_posted TEXT,\n    is_remote INTEGER",
        "date_posted TEXT",
    )

    with sqlite3.connect(db_path) as connection:
        connection.executescript(legacy_schema)

        connection.execute(
            """
            INSERT INTO searches (
                search_id, user_id,
                search_criteria, retrieved_at
            )
            VALUES (?, ?, ?, ?)
            """,
            (
                1,
                "12345",
                '{"search_term": "Developer"}',
                "2026-12-01T12:00:00+00:00",
            ),
        )

        connection.execute(
            """
            INSERT INTO jobs (job_id, title, company)
            VALUES (?, ?, ?)
            """,
            (1, "Legacy Developer", "Acme"),
        )

        connection.execute(
            """
            INSERT INTO search_results (
                search_id, job_id, result_position
            )
            VALUES (?, ?, ?)
            """,
            (1, 1, 1),
        )

    initialize_database(db_path)

    with sqlite3.connect(db_path) as connection:
        columns = {
            row[1]
            for row in connection.execute(
                "PRAGMA table_info(jobs)"
            ).fetchall()
        }

        assert "is_remote" in columns

        for table in ("searches", "jobs", "search_results"):
            count = connection.execute(
                f"SELECT COUNT(*) FROM {table}"
            ).fetchone()[0]

            assert count == 1

    jobs = get_search_jobs(db_path, 12345, 1)

    assert len(jobs) == 1
    assert jobs[0].title == "Legacy Developer"
    assert jobs[0].company == "Acme"
    assert jobs[0].is_remote is None

    history = get_search_history(db_path, 12345)

    assert history[0]["search_id"] == 1
    assert history[0]["search_criteria"]["search_term"] == "Developer"
def test_repeated_database_initialization(tmp_path):
    db_path = tmp_path / "history.db"
    initialize_database(db_path)

    job = JobPosting(
        title="Remote Developer",
        company="Acme",
        is_remote=True,
    )

    search_id = save_search(
        db_path,
        12345,
        SearchRequest(search_term="Developer"),
        [job],
    )

    initialize_database(db_path)
    initialize_database(db_path)

    with sqlite3.connect(db_path) as connection:
        columns = [
            row[1]
            for row in connection.execute(
                "PRAGMA table_info(jobs)"
            ).fetchall()
        ]

    assert columns.count("is_remote") == 1
    assert get_search_jobs(
        db_path, 12345, search_id
    ) == [job]

    assert len(get_search_history(db_path, 12345)) == 1
def test_remote_status_change_preserves_history(tmp_path):
    db_path = tmp_path / "history.db"
    initialize_database(db_path)

    request = SearchRequest(search_term="Developer")

    original_job = JobPosting(
        title="Python Developer",
        company="Acme",
        url="https://example.com/job/1",
        is_remote=True,
    )

    updated_job = JobPosting(
        title="Python Developer",
        company="Acme",
        url="https://example.com/job/1",
        is_remote=False,
    )

    first_id = save_search(
        db_path, 12345, request, [original_job]
    )

    second_id = save_search(
        db_path, 12345, request, [updated_job]
    )

    assert get_search_jobs(
        db_path, 12345, first_id
    ) == [original_job]

    assert get_search_jobs(
        db_path, 12345, second_id
    ) == [updated_job]

    with sqlite3.connect(db_path) as connection:
        count = connection.execute(
            "SELECT COUNT(*) FROM jobs"
        ).fetchone()[0]

    assert count == 2
def test_get_historical_candidates(tmp_path):
    db_path = tmp_path / "history.db"
    initialize_database(db_path)

    job = JobPosting(
        title="Python Developer",
        company="Acme",
        location="Philadelphia",
        url="https://example.com/job/1",
        description="Python development experience required.",
        site="indeed",
        date_posted="2026-12-01",
        is_remote=True,
    )

    search_id = save_search(
        db_path,
        12345,
        SearchRequest(search_term="Python developer"),
        [job],
    )

    candidates = get_historical_candidates(
        db_path, 12345
    )

    history = get_search_history(db_path, 12345)

    with sqlite3.connect(db_path) as connection:
        job_id = connection.execute(
            """
            SELECT job_id FROM search_results
            WHERE search_id = ?
            """,
            (search_id,),
        ).fetchone()[0]

    assert len(candidates) == 1
    assert candidates[0]["job_id"] == job_id
    assert candidates[0]["job"] == job
    assert candidates[0]["retrieved_at"] == history[0]["retrieved_at"]
def test_historical_candidate_deduplication(tmp_path):
    db_path = tmp_path / "history.db"
    initialize_database(db_path)

    shared_job = JobPosting(
        title="Python Developer",
        company="Acme",
        url="https://example.com/job/1",
        is_remote=True,
    )

    other_job = JobPosting(
        title="Backend Developer",
        company="Acme",
        url="https://example.com/job/2",
    )

    save_search(
        db_path,
        12345,
        SearchRequest(search_term="Python developer"),
        [shared_job],
    )

    save_search(
        db_path,
        12345,
        SearchRequest(search_term="Backend developer"),
        [shared_job, other_job],
    )

    candidates = get_historical_candidates(
        db_path, 12345
    )

    assert len(candidates) == 2

    candidate_jobs = [
        candidate["job"] for candidate in candidates
    ]

    assert candidate_jobs.count(shared_job) == 1
    assert candidate_jobs.count(other_job) == 1

    candidate_ids = {
        candidate["job_id"] for candidate in candidates
    }

    assert len(candidate_ids) == 2
def test_historical_candidate_latest_timestamp(tmp_path):
    db_path = tmp_path / "history.db"
    initialize_database(db_path)

    shared_job = JobPosting(
        title="Python Developer",
        company="Acme",
    )

    other_job = JobPosting(
        title="Data Analyst",
        company="Acme",
    )

    request = SearchRequest(search_term="Developer")

    first_id = save_search(
        db_path, 12345, request, [shared_job]
    )

    second_id = save_search(
        db_path, 12345, request, [shared_job]
    )

    third_id = save_search(
        db_path, 12345, request, [other_job]
    )

    first_timestamp = "2026-12-01T12:00:00+00:00"
    second_timestamp = "2026-12-03T12:00:00+00:00"
    third_timestamp = "2026-12-02T12:00:00+00:00"

    with sqlite3.connect(db_path) as connection:
        connection.executemany(
            """
            UPDATE searches
            SET retrieved_at = ?
            WHERE search_id = ?
            """,
            [
                (first_timestamp, first_id),
                (second_timestamp, second_id),
                (third_timestamp, third_id),
            ],
        )

    candidates = get_historical_candidates(
        db_path, 12345
    )

    assert len(candidates) == 2

    assert candidates[0]["job"] == shared_job
    assert candidates[0]["retrieved_at"] == second_timestamp

    assert candidates[1]["job"] == other_job
    assert candidates[1]["retrieved_at"] == third_timestamp
def test_historical_candidate_user_isolation(tmp_path):
    db_path = tmp_path / "history.db"
    initialize_database(db_path)

    shared_job = JobPosting(
        title="Python Developer",
        company="Acme",
    )

    first_job = JobPosting(
        title="Backend Developer",
        company="Acme",
    )

    second_job = JobPosting(
        title="Data Analyst",
        company="Other",
    )

    first_id = save_search(
        db_path,
        12345,
        SearchRequest(search_term="Developer"),
        [shared_job, first_job],
    )

    second_id = save_search(
        db_path,
        67890,
        SearchRequest(search_term="Analyst"),
        [shared_job, second_job],
    )

    first_timestamp = "2026-12-01T12:00:00+00:00"
    second_timestamp = "2026-12-02T12:00:00+00:00"

    with sqlite3.connect(db_path) as connection:
        connection.executemany(
            """
            UPDATE searches
            SET retrieved_at = ?
            WHERE search_id = ?
            """,
            [
                (first_timestamp, first_id),
                (second_timestamp, second_id),
            ],
        )

    first_candidates = get_historical_candidates(
        db_path, 12345
    )

    second_candidates = get_historical_candidates(
        db_path, 67890
    )

    assert len(first_candidates) == 2
    assert len(second_candidates) == 2

    first_jobs = [
        candidate["job"] for candidate in first_candidates
    ]

    second_jobs = [
        candidate["job"] for candidate in second_candidates
    ]

    assert shared_job in first_jobs
    assert first_job in first_jobs
    assert second_job not in first_jobs

    assert shared_job in second_jobs
    assert second_job in second_jobs
    assert first_job not in second_jobs

    first_shared = next(
        candidate for candidate in first_candidates
        if candidate["job"] == shared_job
    )

    second_shared = next(
        candidate for candidate in second_candidates
        if candidate["job"] == shared_job
    )

    assert first_shared["job_id"] == second_shared["job_id"]

    assert first_shared["retrieved_at"] == first_timestamp
    assert second_shared["retrieved_at"] == second_timestamp
def test_empty_historical_candidates(tmp_path):
    db_path = tmp_path / "history.db"
    initialize_database(db_path)

    save_search(
        db_path,
        67890,
        SearchRequest(search_term="Developer"),
        [JobPosting(title="Developer", company="Acme")],
    )

    assert get_historical_candidates(
        db_path, 12345
    ) == []
def test_historical_candidates_exclude_pruned_jobs(tmp_path):
    db_path = tmp_path / "history.db"
    initialize_database(db_path)

    old_job = JobPosting(
        title="Old Developer",
        company="Acme",
    )

    new_job = JobPosting(
        title="New Developer",
        company="Acme",
    )

    save_search(
        db_path,
        12345,
        SearchRequest(search_term="Old developer"),
        [old_job],
        history_limit=1,
    )

    save_search(
        db_path,
        67890,
        SearchRequest(search_term="Old developer"),
        [old_job],
    )

    save_search(
        db_path,
        12345,
        SearchRequest(search_term="New developer"),
        [new_job],
        history_limit=1,
    )

    candidates = get_historical_candidates(
        db_path, 12345
    )

    other_candidates = get_historical_candidates(
        db_path, 67890
    )

    assert len(candidates) == 1
    assert candidates[0]["job"] == new_job

    assert len(other_candidates) == 1
    assert other_candidates[0]["job"] == old_job
