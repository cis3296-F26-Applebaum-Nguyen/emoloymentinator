---
sidebar_position: 1
sidebar_label: System Overview
---

# System Overview

## Persistent Job Storage
- Purpose: To preserve the results of a user's previous queries for easy recollection and to save up on making external requests
- Technology: SQLite, Python sqlite3 module
- Initialization: Database is created during startup by default in job_history.db
- User Association: All searches are saved to a user's Discord ID
- Storage Efficiency: No identical job postings are stored; separate searches do not affect this
- Current Scope: Database internally preserves individual search history, search history accessible via slash history command
- Retention: Saves past 5 searches
- Cleanup: Automatically deletes old searches and unreferenced jobs

## Job Search
- Purpose: Search for jobs on discord
- Technology: AI agents, Discord, JobSpy
- Uses AI to convert search queries into acceptable search criteria for JobSpy
- JobSpy retrives relevant job listings
- Discord uses interactive embeds to display results

## Search History
- Purpose: Allow users to revist past searches
- Users access history through /history and dropdown menu
- Retrieving history instead of search consumes no external API request
- Users can only view/access their own search history

## Intelligent Result Reuse
- Purpose: Reduce external API use (follow up for Persistent Job Storage)
- AI matching to check new query against old search
- User can choose to use old results or not
- Falls back to normal search behavior if unable to perform successfully or produce acceptable results
- Users warned that old listings may have already been taken