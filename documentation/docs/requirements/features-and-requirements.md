---
sidebar_position: 4
sidebar_label: Features and Requirements
---

# Features and Requirements

## Main Feature: Bot /search Command
### Feature Overview
Main interaction with the bot- allows user to submit a query for the bot to return suitable jobs that match the query contents. This allows users who can use/already use the free service of Discord to assist them in finding jobs, saving them the trouble of running into any costs trying to apply somewhere. (v.1)
### Functional Requirements
- Accept and check user queries
- Find and show relevant job listings
- Navigate results of search, working links in results
- Error handling with unsuccessful searches
### Non-Functional Requirements
- Easy to use and free
- Secure storage of credentials
- Consistent functionality
### Design and Architecture
Separate parts handle all of the following:
- Discord Interactions
- AI query parsing
- Job scraping
- Result presentation
### Testing and Verification
- Live Discord Testing
- Built-in automated Testing
- Real User Testing

## Feature: Location Filtering for /search
### Feature Overview
JobSpy results don't always match the location the user asked for. Results are now filtered and ranked after searching so jobs in the requested city, state, or area show first.
### Functional Requirements
- Accepts a city and state, a state, or an informal area
- Areas are converted into a list of towns using the AI
- Exact matches shown first, followed by remote jobs
- If nothing matches, the closest results are shown with a notice to the user
### Non-Functional Requirements
- Fetches 40 jobs, returns at most 20
- Search does not fail if the area cannot be resolved
### Design and Architecture
location.py handles parsing, scoring, and filtering. query_parser.py resolves areas into towns, and job_search.py filters the results.
### Testing and Verification
test_location.py covers matching, ranking, the fallback notice, and area resolving.

## Feature: Bot /history Command
### Feature Overview
Command that allows access to past searches, saving user from making repeat searches.
### Functional Requirements
- Display and navigate past searches
- Display previous job listings and links
- Retain past 5 successful searches per user
- Automatically remove searches exceeding retention limit
### Non-Functional Requirements
- Persistent storage even through bot restart
- User data is isolated and individualized
- No external API requests required for history retrieval
### Design and Architecture
- SQLite database for persistent storage
- Discord dropdown menu for selecting previous searches
### Testing and Verification
- Automated and live testing of history retriveal, retention, and navigation as well as user isolation

## Intelligent Historical Result Reuse
### Feature Overview
Uses AI to check if current search matches past search and prompts to display that instead.
### Functional Requirements
- Evaluate previous listings against new searches
- Respect explicit search requirements
- Prevent invalid and duplicate results
- Allow users to choose between history and fresh search
- Display retrieval dates and warn about old listings
- Perform normal search if matching fails or no suitable results exist
### Non-Functional Requirements
- Reduce unnecessary API use
- Keep user data isolated
- Preserve normal search if history search fails
### Design and Architecture
History matching component connects the following:
- Existing database
- AI service
- Discord search interface
### Testing and Verification
- Automated and live testing of history matching, result validation, user choices, and fallback behavior
