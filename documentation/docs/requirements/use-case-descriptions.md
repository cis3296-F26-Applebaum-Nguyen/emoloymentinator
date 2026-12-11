---
sidebar_position: 5
sidebar_label: Use-Case Descriptions
---

# Use-Case Descriptions

## Use-Case: Job Search and Smart Search

**Actor: Discord User**

**Goal: Perform job search**

**Preconditions: Bot installed and online (not necessarily by the user)**

### Main Flow (Normal Search)
1. User performs /search
2. User types in search query
3. Bot takes a few moments to perform search

**Outcome: Bot returns job listings in interactive embedded message in Discord**

### Alternative Flow I (Has History, Fresh Search)

**Preconditions: has past search(es)**

1. Existing user performs /search
2. User has prior searches- AI checks job listings from user's saved searches
3. AI finds relevant matches to user query- prompts user to display those past results instead
4. User decides to perform search anyway

**Outcome: Bot returns job listings in interactive embedded message in Discord**

### Alternative Flow II (Has History, Saved Results)

**Preconditions: has past search(es)**

1. Existing user performs /search
2. User has prior searches- AI checks job listings from user's saved searches
3. AI finds relevant matches to user query- prompts user to display those past results instead
4. User chooses to view past listings
5. Bot warns past listings may not still be available

**Outcome: Bot returns job listings in interactive embedded message in Discord from the database instead of performing a fresh search**

**Fallback: A normal search is performed if no relevant historical listings are found or historical matching fails.**

## Use Case: Search History

**Actor: Discord User**

**Goal: Access previously retrieved job listings**

**Preconditions: Bot installed and online**

### Main Flow
1. Existing user performs /history
2. Bot returns dropdown menu of up to past 5 searches
3. User clicks option relevant to their need

**Outcome: Bot returns job listings from option user clicked and user can navigate through them as if it were a fresh search**

### Alternative Flow
1. New user performs /history

**Outcome: Bot informs user their history is empty, as they have made no searches**