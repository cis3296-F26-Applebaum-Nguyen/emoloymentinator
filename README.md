<div align="center">

# Employmentinator

CIS 3296, Section 5
Keywords: job hunting, job reviewing, Discord bot, discord.py, Python, language models, natural language processing, OpenRouter, API's, web scraping, Docker.

</div>

## Project Abstract

This document proposes a Discord bot that lets job seekers find and evaluate job postings by describing what they want in plain English. A user types a slash command such as "find me entry level software engineering jobs in Florida using Azure, AWS, Python, and C that pay at least $50,000." An AI model converts that request into a structured search, an open-source scraping library retrieves matching postings, and the AI then reviews the results and summarizes them. The bot posts the reviewed results to a Discord channel.

## High-Level Requirements

From the user's point of view, the bot should:

- Accept a plain-English job search request through a Discord slash command.
- Understand the request (role, experience level, location, skills, minimum salary) without requiring a special format.
- Search multiple job boards and return matching postings.
- Review each posting with AI and produce a short, readable summary of what the role involves and how well it matches the - request.
- Post the reviewed results to a designated Discord channel, with a link to each original posting.

## Conceptual Design

This project uses a layered architecture.

Flow:

1. Slash command: the Discord bot receives the command and immediately acknowledges it.

2. Parsing (AI call): JSON format, for example {"search_term": "software engineer", "location": "Florida", "min_salary": 50000, "skills": ["Azure", "AWS", "Python", "C"]}. The code validates the JSON before continuing.

3. Retrieval/Scraping: the coordinator passes the parsed fields to JobSpy, an open-source Python library that scrapes several job boards.

4. Review (AI call): each remaining posting is sent to the AI, which summarizes it and evaluates it against the original request (for example, whether it requires the requested skills and is truly entry level).

5. Output: the Discord bot formats the reviews and posts them to the channel.

Note: The AI model is accessed through OpenRouter, a service that provides one API for many hosted models, using a model(s) from its free tier (the specific model will be selected during development).

The application will be packaged with Docker, which bundles the code and its dependencies into a "container" so it runs the same way on every machine. Python and discord.py are the proposed starting stack, and technology choices remain open to input from future team members.

## Required Resources

- Knowledge to acquire: Discord bot and slash command API (discord.py), how JobSpy works, prompting a model to return reliable JSON, calling the OpenRouter API, and Docker basics.
- Software: Python, discord.py, JobSpy, and Docker. (STC)
- Accounts: Discord application and bot token, a test Discord server, and an OpenRouter account with an API key, all at no cost. Free-tier limits change over time, so they will be checked throughout development.
- Hardware: Running the bot continuously may require a small host, to be determined during development.

## Background and References

The santanulabs blog post, "Discord Job Scout Bot with Google Gemini ADK and FastAPI," served as the inspiration for this project. The post describes JobScout, a Discord bot with slash commands for both structured and natural-language job search. In the backend, a Gemini model acts as an orchestrator that decides which of five job board integrations to call (LinkedIn, Google Jobs, Adzuna, Jooble, and Remotive).

This project shares the same core idea of running an AI-assisted job search from inside Discord, but takes a smaller and simpler approach:

- Fixed pipeline instead of an AI orchestrator: the AI performs two defined tasks (turning the request into structured JSON, and reviewing the results), while the program's own code controls the order of steps. In the blog's design, the AI model decides which tools to call. A fixed pipeline is easier to test and debug, and it works well with smaller free models.
- One scraping library: JobSpy covers multiple job boards in a single integration, whereas the blog's bot wraps five separate sources, several of which need their own API keys or paid services.
- AI review of each posting: the AI summarizes every posting and evaluates it against the original request, such as whether it requires the requested skills and is truly entry level. The post describes filtering and formatting listings but does not describe this per-posting evaluation.
- Free, swappable model: the AI is accessed through OpenRouter's free tier rather than a single vendor's model.

JobSpy: https://github.com/speedyapply/JobSpy

santanulabs, "Discord Job Scout Bot with Google Gemini ADK and FastAPI": https://www.santanulabs.com/blog/discord-ai-assistant

discord.py documentation: https://discordpy.readthedocs.io/

OpenRouter documentation: https://openrouter.ai/docs

Docker documentation: https://docs.docker.com/

Greenhouse Job Board API: https://developers.greenhouse.io/job-board.html

## Contributors

Andrew - https://github.com/AHuang0414
Dylan - https://github.com/dylan-daniel
Adam - https://github.com/Zelnir
Jeff - https://github.com/Yaeyin
Anthony - https://github.com/Lamspring2023
Michael - https://github.com/Dcljq
