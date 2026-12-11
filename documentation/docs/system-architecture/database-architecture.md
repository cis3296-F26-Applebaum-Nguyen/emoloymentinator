---
sidebar_position: 3
sidebar_label: Database Architecture
---

# Database Architecture

## Database Schema
- searches: Stores retained user searches with a record of their Discord ID, the timestamp, and what was searched for
- jobs: Stores all jobs retrieved by searches for future recollection using job ID; identical job postings are not duplicated. Remote work status is also stored
- search_results: Record which job IDs belong to which search- preserves original result order as well
## Storage and Retrieval
- initialize_database(): create/initialize database if not already present, handles update to existing database schema
- save_search(): saves searches, results, and everything associated with them while checking for duplicate job postings before saving. Also handles search retention and automatic cleanup
- get_search_history(): retrieves a user's search history starting with the latest query
- get_search_jobs(): retrieves all job postings from a search from a particular user
- get_historical_candidates(): Retrieves prievously saved jobs associated with a user for AI-assisted history matching
## Data Isolation
- The retrieval functions check a user's Discord ID, and then retrieves results based on the ID
## Retention and Cleanup
- Retains past 5 successful searches per user
- Automatically remove older searches when retention limited is exceeded
- Delete unreferenced jobs while keeping jobs associated with other searches
- Performs storage and cleanup with single database transactions