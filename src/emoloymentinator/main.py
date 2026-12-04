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
from src.core.database import (
    initialize_database,
    save_search,
    get_search_history,
    get_search_jobs,
    get_historical_candidates,
)
from src.core.history_matcher import match_historical_jobs
from src.core.job_review import review_posting
from src.core.job_search import search_jobs_async
from src.core.query_parser import parse_search_request
from src.core.result_store import save_results
from src.core.local_model import ensure_local_model, make_local_ai, preload_model


def start_local_model(settings) -> bool:
    """Get the local model ready. Returns True if it can be used."""
    try:
        ensure_local_model(settings.local_model, settings.local_ai_url)   # download if missing
        preload_model(settings.local_model, settings.local_ai_url)        # load into memory
        return True
    except Exception as error:
        # Don't crash the bot. Print what went wrong and carry on without the local model
        print(f"Local model unavailable: {error}")
        return False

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
        
    local_ready = settings.use_local_model and start_local_model(settings)
    if not settings.ai_key and not local_ready:
        raise RuntimeError("No AI available. Set GEMINI_API_KEY or enable the local model.")

    cloud_ai = (
        partial(ask_ai, api_key=settings.ai_key, model=settings.ai_model)
        if settings.ai_key else None
    )
    local_ai = (
        make_local_ai(settings.local_model, settings.local_ai_url)
        if local_ready else None
    )
    
    # TEMPORARY until the fallback chain is merged.
    # "a or b" means: use a if it exists, otherwise b.
    parse_ai = cloud_ai or local_ai     # parsing: cloud AI preferred, fallback to local if needed
    review_ai = cloud_ai or local_ai    # reviews: cloud AI preferred, fallback to local if needed

    parser = partial(parse_search_request, ai_fn=parse_ai)
    reviewer = partial(review_posting, ask_ai=review_ai)
    
    database_path = REPOSITORY_ROOT / settings.database_path
    initialize_database(database_path)
    history_saver = partial(save_search, database_path)
    history_getter = partial(get_search_history, database_path)
    history_jobs_getter = partial(get_search_jobs, database_path)
    historical_candidates_getter = partial(
        get_historical_candidates,
        database_path,
    )
    history_matcher = partial(
        match_historical_jobs,
        ai_fn=ai,
    )

    bot = create_bot(parser, search_jobs_async, save_results, reviewer, save_history_fn=history_saver, history_getter=history_getter, history_jobs_getter=history_jobs_getter, historical_candidates_getter=historical_candidates_getter, history_match_fn=history_matcher)
    bot.run(settings.discord_token)


if __name__ == "__main__":
    main()
