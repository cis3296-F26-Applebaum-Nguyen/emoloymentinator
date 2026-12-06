---
sidebar_position: 1
---
# Introduction

## What is Employboo?

Employboo is a discord bot that can scrape jobs on the web. Users call a /search command to invoke a query where the user can type out a sentence such as "find me a cyber security job in Phialdlephia, Pennsylvania" which then invokes an AI api call to parse the request and pick out keywords to enable the JobSpy library function to search for the specific jobs using those keywords parsed by the AI. A database is used to store recently searched jobs to prevent duplicate searches. There is also an AI fallback chain in case the current AI is too busy to parse the user's request.