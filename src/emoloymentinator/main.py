"""Starts Employmentinator and connects bot and core components."""

import logging
import sys
from functools import partial
from pathlib import Path

# Running this file directly does not automatically put the repository root
# on Python's import path.
REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
if str(REPOSITORY_ROOT) not in sys.path:
    sys.path.insert(0, str(REPOSITORY_ROOT))

from src.bot.bot import create_bot
from src.core.ai_client import ask_ai
from src.core.config import load_config
from src.core.database import initialize_database, save_search
from src.core.job_review import review_posting
from src.core.job_search import search_jobs_async
from src.core.query_parser import parse_search_request
from src.core.result_store import save_results

logging.basicConfig(level=logging.INFO)


def main() -> None:
    settings = load_config()
    if not settings.discord_token:
        raise RuntimeError(
            "DISCORD_BOT_TOKEN is not set. "
            "Please configure your Discord bot token."
        )

    parser = partial(parse_search_request, ai_fn=ask_ai)
    reviewer = partial(review_posting, ask_ai=ask_ai)
    database_path = REPOSITORY_ROOT / settings.database_path
    initialize_database(database_path)
    history_saver = partial(save_search, database_path)

    bot = create_bot(parser, search_jobs_async, save_results, reviewer, save_history_fn=history_saver)
    bot.run(settings.discord_token)


if __name__ == "__main__":
    main()
